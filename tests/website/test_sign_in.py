from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.auth.models import User
from django.test import Client

GITHUB_USER = {"id": 101, "login": "jana-n", "name": "Jana Nováková", "email": None}
GITHUB_EMAILS = [{"email": "jana@example.org", "primary": True, "verified": True}]
GOOGLE_USER = {
    "id": "202",
    "email": "jana@example.org",
    "verified_email": True,
    "given_name": "Jana",
    "family_name": "Nováková",
}


class FakeProviderResponse:
    def __init__(self, provider_answer, status_code=200):
        self.provider_answer = provider_answer
        self.status_code = status_code
        self.ok = status_code < 400
        self.text = str(provider_answer)
        self.headers = {"content-type": "application/json"}

    def json(self):
        return self.provider_answer

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(self.status_code)


class FakeProviderSession:
    """Answers allauth's calls to GitHub and Google like the real providers would."""

    def __init__(self, github_user=GITHUB_USER, github_emails=GITHUB_EMAILS, google_user=GOOGLE_USER):
        self.answers_by_url = {
            "https://github.com/login/oauth/access_token": {"access_token": "github-token", "token_type": "bearer"},
            "https://api.github.com/user": github_user,
            "https://api.github.com/user/emails": github_emails,
            "https://oauth2.googleapis.com/token": {"access_token": "google-token", "expires_in": 3600},
            "https://www.googleapis.com/oauth2/v2/userinfo": google_user,
        }

    def request(self, method, url, **request_options):
        return FakeProviderResponse(self.answers_by_url[url])

    def get(self, url, **request_options):
        return self.request("GET", url)

    def post(self, url, **request_options):
        return self.request("POST", url)

    def __enter__(self):
        return self

    def __exit__(self, *exception_details):
        return False


@pytest.fixture
def configured_providers(settings):
    settings.SOCIALACCOUNT_PROVIDERS = {
        "github": {"APP": {"client_id": "github-client", "secret": "s"}, "SCOPE": ["read:user", "user:email"]},
        "google": {"APP": {"client_id": "google-client", "secret": "s"}, "SCOPE": ["profile", "email"]},
    }


@pytest.fixture
def fake_providers(monkeypatch):
    provider_session = FakeProviderSession()
    monkeypatch.setattr(
        "allauth.socialaccount.adapter.DefaultSocialAccountAdapter.get_requests_session",
        lambda adapter: provider_session,
    )
    return provider_session


def start_sign_in(client, provider: str, callback_url: str = "/"):
    redirect_response = client.post(
        "/_allauth/browser/v1/auth/provider/redirect",
        {"provider": provider, "process": "login", "callback_url": callback_url},
    )
    assert redirect_response.status_code == 302
    return urlparse(redirect_response["Location"])


def finish_sign_in(client, provider: str, authorize_url):
    state = parse_qs(authorize_url.query)["state"][0]
    return client.get(f"/accounts/{provider}/login/callback/", {"code": "authorization-code", "state": state})


def sign_in(client, provider: str, callback_url: str = "/"):
    return finish_sign_in(client, provider, start_sign_in(client, provider, callback_url))


@pytest.mark.spec("WEB-SIGNIN-1")
def test_github_sign_in_creates_the_account_and_returns_to_the_page(client, db, configured_providers, fake_providers):
    authorize_url = start_sign_in(client, "github", "/?point=3")
    callback_response = finish_sign_in(client, "github", authorize_url)

    assert authorize_url.netloc == "github.com"
    assert parse_qs(authorize_url.query)["redirect_uri"] == ["http://testserver/accounts/github/login/callback/"]
    assert callback_response.status_code == 302
    assert callback_response["Location"] == "/?point=3"
    assert client.get("/api/v1/session").json() | {"providers": None} == {
        "is_signed_in": True,
        "display_name": "Jana N.",
        "is_staff": False,
        "providers": None,
    }


@pytest.mark.spec("WEB-SIGNIN-1")
def test_google_sign_in_uses_given_and_family_name(client, db, configured_providers, fake_providers):
    sign_in(client, "google")

    signed_in_account = User.objects.get()
    assert (signed_in_account.first_name, signed_in_account.last_name) == ("Jana", "Nováková")
    assert client.get("/api/v1/session").json()["display_name"] == "Jana N."


@pytest.mark.spec("WEB-SIGNIN-2")
def test_github_account_without_any_email_signs_in_without_a_signup_step(client, db, configured_providers, monkeypatch):
    no_email_session = FakeProviderSession(github_user=GITHUB_USER | {"name": None}, github_emails=[])
    monkeypatch.setattr(
        "allauth.socialaccount.adapter.DefaultSocialAccountAdapter.get_requests_session",
        lambda adapter: no_email_session,
    )

    assert sign_in(client, "github")["Location"] == "/"
    assert client.get("/api/v1/session").json()["display_name"] == "jana-n"


@pytest.mark.spec("WEB-SIGNIN-3")
def test_signing_in_again_uses_the_same_account(client, db, configured_providers, fake_providers):
    sign_in(client, "github")
    client.logout()

    sign_in(client, "github")

    assert User.objects.count() == 1


@pytest.mark.spec("WEB-SIGNIN-3")
def test_google_and_github_with_the_same_verified_email_are_one_account(
    client, db, configured_providers, fake_providers
):
    sign_in(client, "google")
    client.logout()

    sign_in(client, "github")

    assert User.objects.count() == 1
    assert sorted(User.objects.get().socialaccount_set.values_list("provider", flat=True)) == ["github", "google"]


@pytest.mark.spec("WEB-SIGNIN-4")
def test_cancelled_sign_in_returns_to_the_page_with_an_error(client, db, configured_providers, fake_providers):
    authorize_url = start_sign_in(client, "github")
    state = parse_qs(authorize_url.query)["state"][0]

    cancel_response = client.get("/accounts/github/login/callback/", {"error": "access_denied", "state": state})

    assert cancel_response.status_code == 302
    assert urlparse(cancel_response["Location"]).path == "/"
    assert parse_qs(urlparse(cancel_response["Location"]).query)["error"] == ["cancelled"]
    assert client.get("/api/v1/session").json()["is_signed_in"] is False


@pytest.mark.spec("WEB-SIGNIN-5")
def test_sign_in_never_returns_to_another_site(client, db, configured_providers, fake_providers):
    redirect_response = client.post(
        "/_allauth/browser/v1/auth/provider/redirect",
        {"provider": "github", "process": "login", "callback_url": "https://evil.example/steal"},
    )

    assert redirect_response.status_code == 302
    assert urlparse(redirect_response["Location"]).path == "/login"
    assert "evil.example" not in redirect_response["Location"]


@pytest.mark.spec("WEB-SIGNIN-6")
def test_session_lists_only_configured_providers(client, db, settings):
    settings.SOCIALACCOUNT_PROVIDERS = {
        "github": {"APP": {"client_id": "github-client", "secret": "s"}},
        "google": {"APP": {"client_id": "", "secret": ""}},
    }

    assert client.get("/api/v1/session").json()["providers"] == ["github"]


@pytest.mark.spec("WEB-SIGNIN-6")
def test_unconfigured_provider_cannot_be_started(client, db, settings):
    settings.SOCIALACCOUNT_PROVIDERS = {"github": {"APP": {"client_id": "", "secret": ""}}}

    redirect_response = client.post(
        "/_allauth/browser/v1/auth/provider/redirect", {"provider": "github", "process": "login", "callback_url": "/"}
    )

    assert "github.com" not in redirect_response.get("Location", "")


@pytest.mark.spec("WEB-SIGNIN-3")
def test_unverified_github_email_never_signs_into_an_existing_account(client, db, configured_providers, monkeypatch):
    unverified_session = FakeProviderSession(
        github_emails=[{"email": "jana@example.org", "primary": True, "verified": False}]
    )
    monkeypatch.setattr(
        "allauth.socialaccount.adapter.DefaultSocialAccountAdapter.get_requests_session",
        lambda adapter: unverified_session,
    )
    sign_in(client, "google")
    google_account = User.objects.get()
    client.logout()

    sign_in(client, "github")

    signed_in_account_id = int(client.session["_auth_user_id"]) if "_auth_user_id" in client.session else None
    assert signed_in_account_id != google_account.id
    assert not google_account.socialaccount_set.filter(provider="github").exists()


PROXIED_SITE_HOST = "localtraffic.example"


@pytest.mark.spec("WEB-SIGNIN-7")
def test_sign_in_behind_the_https_proxy_passes_csrf_and_gets_an_https_callback(db, configured_providers, settings):
    settings.ALLOWED_HOSTS = [PROXIED_SITE_HOST]
    browser_behind_proxy = Client(enforce_csrf_checks=True, HTTP_HOST=PROXIED_SITE_HOST, HTTP_X_FORWARDED_PROTO="https")
    csrf_token = browser_behind_proxy.get("/api/v1/session").cookies["csrftoken"].value

    redirect_response = browser_behind_proxy.post(
        "/_allauth/browser/v1/auth/provider/redirect",
        {"provider": "google", "process": "login", "callback_url": "/", "csrfmiddlewaretoken": csrf_token},
        HTTP_ORIGIN=f"https://{PROXIED_SITE_HOST}",
    )

    assert redirect_response.status_code == 302
    authorize_url = urlparse(redirect_response["Location"])
    assert parse_qs(authorize_url.query)["redirect_uri"] == [
        f"https://{PROXIED_SITE_HOST}/accounts/google/login/callback/"
    ]
