import pytest


@pytest.mark.spec("WEB-SESSION-1")
def test_session_of_a_visitor_sets_the_csrf_cookie(client, db):
    session_response = client.get("/api/v1/session")

    assert session_response.json() == {"is_signed_in": False, "display_name": None, "is_staff": False, "providers": []}
    assert "csrftoken" in session_response.cookies


@pytest.mark.spec("WEB-SESSION-1")
def test_session_of_a_signed_in_user_has_the_display_name(owner_client):
    assert owner_client.get("/api/v1/session").json() | {"providers": None} == {
        "is_signed_in": True,
        "display_name": "Jana N.",
        "is_staff": False,
        "providers": None,
    }


@pytest.mark.spec("WEB-SESSION-1")
def test_session_tells_staff_apart(staff_client):
    assert staff_client.get("/api/v1/session").json()["is_staff"] is True


@pytest.fixture
def built_website(settings, tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>localtraffic.live</title>")
    (tmp_path / "assets" / "app.js").write_text("console.log('app')")
    settings.WEBSITE_DIST_DIR = tmp_path
    return tmp_path


@pytest.mark.spec("WEB-FILES-1")
@pytest.mark.parametrize("page_path", ["/", "/d/dev_0123456789abcdef", "/kodanska-group", "/me/devices/x"])
def test_website_pages_answer_with_the_single_page_app(client, built_website, page_path):
    page_response = client.get(page_path)

    assert page_response.status_code == 200
    assert b"localtraffic.live" in b"".join(page_response.streaming_content)


@pytest.mark.spec("WEB-FILES-1")
def test_built_assets_are_served_with_their_type(client, built_website):
    asset_response = client.get("/assets/app.js")

    assert asset_response.status_code == 200
    assert "javascript" in asset_response["Content-Type"]


@pytest.mark.spec("WEB-FILES-1")
@pytest.mark.parametrize("escaping_path", ["/assets/../../secret.txt", "/assets/%2e%2e/%2e%2e/secret.txt"])
def test_assets_outside_the_build_are_not_served(client, built_website, escaping_path):
    (built_website.parent / "secret.txt").write_text("secret")

    escaping_response = client.get(escaping_path)

    assert escaping_response.status_code in (400, 404)
    assert b"secret" not in b"".join(getattr(escaping_response, "streaming_content", [escaping_response.content]))


@pytest.mark.spec("WEB-FILES-1")
def test_api_paths_are_not_swallowed_by_the_website(client, built_website, db):
    assert client.get("/api/v1/nowhere").status_code == 404
    assert client.get("/api/v1/health").json() == {"status": "ok"}
