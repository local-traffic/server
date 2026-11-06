import re
from urllib.parse import parse_qs

import pytest
from playwright.sync_api import expect

from tests.ui.conftest import report_public_camera

pytestmark = pytest.mark.ui

KODANSKA = {
    "lat": 50.0697,
    "lon": 14.4589,
    "in_bearing_deg": 90,
    "in_label": "towards centre",
    "out_label": "out of town",
}


@pytest.fixture
def sign_in_providers(settings):
    settings.SOCIALACCOUNT_PROVIDERS = {
        "github": {"APP": {"client_id": "github-client", "secret": "s"}},
        "google": {"APP": {"client_id": "google-client", "secret": "s"}},
    }


@pytest.fixture
def public_camera(client, paired_device, device_key, transactional_db):
    return report_public_camera(
        client, paired_device, device_key, "Kodaňská", KODANSKA, {"in": {"car": 3, "bicycle": 1}, "out": {"car": 2}}
    )


def open_front_page(website, query: str = ""):
    website.goto(f"{website.base_url}/{query}")
    expect(website.get_by_test_id("traffic-map")).to_be_visible()


@pytest.mark.spec("WEB-HOME-1")
def test_top_bar_has_the_brand_and_sign_in(website, transactional_db):
    open_front_page(website)

    expect(website.get_by_test_id("brand")).to_have_text("localtraffic.live")
    expect(website.get_by_role("button", name="Sign in")).to_be_visible()
    assert website.console_errors == []


@pytest.mark.spec("WEB-HOME-1")
def test_sign_in_with_github_posts_to_allauth(website, transactional_db, sign_in_providers):
    posted_forms = []
    website.route(
        "**/_allauth/browser/v1/auth/provider/redirect",
        lambda route: posted_forms.append(route.request.post_data) or route.fulfill(status=200, body="redirected"),
    )
    open_front_page(website)

    website.goto(f"{website.base_url}/?point=7")
    website.get_by_role("button", name="Sign in").click()
    website.get_by_role("button", name="Continue with GitHub").click()

    expect(website.get_by_text("redirected")).to_be_visible()
    posted_fields = parse_qs(posted_forms[0])
    assert posted_fields["provider"] == ["github"]
    assert posted_fields["callback_url"] == ["/?point=7"]
    assert posted_fields["process"] == ["login"]
    assert posted_fields["csrfmiddlewaretoken"][0]


@pytest.mark.spec("WEB-HOME-1")
def test_signed_in_user_sees_the_name_and_signs_out(website, device_owner, live_server, client):
    client.force_login(device_owner)
    website.context.add_cookies(
        [{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}]
    )
    open_front_page(website)

    expect(website.get_by_test_id("account-menu-button")).to_have_text("Jana N.")
    website.get_by_test_id("account-menu-button").click()
    website.get_by_role("menuitem", name="Sign out").click()

    expect(website.get_by_role("button", name="Sign in")).to_be_visible()


@pytest.mark.spec("WEB-HOME-2")
def test_map_opens_on_the_czech_republic(website, transactional_db):
    open_front_page(website)

    expect(website).to_have_url(re.compile(r"#6\.\d+/49\.8\d*/15\.4\d*"))


@pytest.mark.spec("WEB-HOME-2")
def test_map_shows_one_arrow_per_public_camera(website, public_camera, device_owner, device_key):
    open_front_page(website)

    camera_markers = website.get_by_test_id("camera-marker")
    expect(camera_markers).to_have_count(1)
    expect(camera_markers.first).to_have_attribute("aria-label", re.compile("Kodaňská"))


@pytest.mark.spec("WEB-HOME-4")
def test_map_without_public_cameras_says_so(website, transactional_db):
    open_front_page(website)

    expect(website.get_by_test_id("no-cameras")).to_be_visible()


@pytest.mark.spec("WEB-HOME-3")
def test_clicking_a_camera_shows_its_statistics_below_the_map(website, public_camera):
    open_front_page(website)

    website.get_by_test_id("camera-marker").first.click()

    camera_panel = website.get_by_test_id("camera-panel")
    expect(camera_panel).to_be_visible()
    expect(camera_panel.get_by_role("heading", name="Kodaňská")).to_be_visible()
    expect(camera_panel.get_by_test_id("total-in")).to_contain_text("48")
    expect(camera_panel.get_by_test_id("total-in")).to_contain_text("towards centre")
    expect(camera_panel.get_by_test_id("total-out")).to_contain_text("24")
    expect(camera_panel.get_by_test_id("class-totals")).to_contain_text("bicycle")
    expect(camera_panel.locator("canvas")).to_be_visible()
    expect(website).to_have_url(re.compile(rf"\?point={public_camera.id}"))
    assert website.console_errors == []


@pytest.mark.spec("WEB-HOME-3")
def test_switching_to_month_asks_for_daily_steps(website, public_camera):
    open_front_page(website, f"?point={public_camera.id}")
    expect(website.get_by_test_id("camera-panel")).to_be_visible()

    with website.expect_request(re.compile(r"/counts\?.*step=1d")):
        website.get_by_role("button", name="Month").click()


@pytest.mark.spec("WEB-HOME-3")
def test_shared_link_opens_the_camera_and_close_hides_it(website, public_camera):
    open_front_page(website, f"?point={public_camera.id}")
    expect(website.get_by_test_id("camera-panel")).to_be_visible()

    website.get_by_role("button", name="Close").click()

    expect(website.get_by_test_id("camera-panel")).to_be_hidden()
    expect(website).not_to_have_url(re.compile(r"point="))


@pytest.mark.spec("WEB-SIGNIN-6")
def test_sign_in_offers_only_configured_providers(website, transactional_db, settings):
    settings.SOCIALACCOUNT_PROVIDERS = {"github": {"APP": {"client_id": "github-client", "secret": "s"}}}
    open_front_page(website)

    website.get_by_role("button", name="Sign in").click()

    expect(website.get_by_role("button", name="Continue with GitHub")).to_be_visible()
    expect(website.get_by_role("button", name="Continue with Google")).to_have_count(0)


@pytest.mark.spec("WEB-SIGNIN-6")
def test_sign_in_without_configured_providers_says_so(website, transactional_db):
    open_front_page(website)

    website.get_by_role("button", name="Sign in").click()

    expect(website.get_by_test_id("sign-in-unavailable")).to_be_visible()


@pytest.mark.spec("WEB-SIGNIN-4")
@pytest.mark.parametrize(
    ("error_query", "expected_message"),
    [("?error=cancelled&error_process=login", "cancelled"), ("login?error=unknown&error_process=login", "failed")],
)
def test_sign_in_errors_are_shown_and_can_be_dismissed(website, transactional_db, error_query, expected_message):
    open_front_page(website, error_query)

    sign_in_error = website.get_by_test_id("sign-in-error")
    expect(sign_in_error).to_contain_text(expected_message)
    sign_in_error.get_by_role("button").click()

    expect(sign_in_error).to_be_hidden()
    expect(website).not_to_have_url(re.compile(r"error="))
