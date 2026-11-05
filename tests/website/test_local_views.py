import pytest
from django.core.cache import cache

from devices.models import CountingPoint, Device
from local_views.area_geometry import is_point_in_area
from local_views.models import LocalView

KODANSKA_AREA = {
    "type": "Polygon",
    "coordinates": [[[14.44, 50.06], [14.47, 50.06], [14.47, 50.08], [14.44, 50.08], [14.44, 50.06]]],
}


@pytest.fixture(autouse=True)
def fresh_cache():
    cache.clear()


@pytest.fixture
def public_points(paired_device, device_owner):
    paired_device.is_public = True
    paired_device.save()
    other_owner_device = Device.objects.create_paired(
        owner=Device._meta.get_field("owner").related_model.objects.create_user(username="petr"),
        name="Neighbour",
        public_key=b"n" * 32,
    )
    other_owner_device.is_public = True
    other_owner_device.save()
    placed = {"in_bearing_deg": 0}
    CountingPoint.objects.create(device=paired_device, name="Inside own", lat=50.07, lon=14.45, **placed)
    CountingPoint.objects.create(device=other_owner_device, name="Inside other", lat=50.075, lon=14.46, **placed)
    CountingPoint.objects.create(device=paired_device, name="Outside", lat=50.10, lon=14.45, **placed)


def create_view(api_client, **view_fields):
    local_view = {"slug": "kodanska-group", "title": "Kodaňská", "area": KODANSKA_AREA} | view_fields
    return api_client.post("/api/v1/me/views", data=local_view, content_type="application/json")


@pytest.mark.spec("WEB-VIEW-2")
@pytest.mark.parametrize(
    ("lon", "lat", "is_inside"),
    [(14.45, 50.07, True), (14.50, 50.07, False), (14.45, 50.09, False), (14.44, 50.065, True)],
)
def test_point_in_area(lon, lat, is_inside):
    assert is_point_in_area(lon, lat, KODANSKA_AREA) is is_inside


@pytest.mark.spec("WEB-VIEW-1")
def test_owner_of_a_device_creates_a_local_view(owner_client, paired_device, device_owner):
    view_response = create_view(owner_client)

    assert view_response.status_code == 201
    assert LocalView.objects.get().owner == device_owner


@pytest.mark.spec("WEB-VIEW-1")
def test_user_without_devices_cannot_create_a_view(stranger_client):
    view_response = create_view(stranger_client)

    assert view_response.status_code == 403
    assert view_response.json()["error"] == "forbidden"


@pytest.mark.spec("WEB-VIEW-1")
def test_taken_slug_is_refused(owner_client, paired_device):
    create_view(owner_client)

    view_response = create_view(owner_client, title="Again")

    assert view_response.status_code == 409
    assert view_response.json()["error"] == "slug_taken"


@pytest.mark.spec("DATA-SLUG-1")
@pytest.mark.parametrize("bad_slug", ["ab", "Kodanska", "kodanska group", "admin", "me", "api", "x" * 61, "-a-b"])
def test_slug_rules(owner_client, paired_device, bad_slug):
    view_response = create_view(owner_client, slug=bad_slug)

    assert view_response.status_code == 422


@pytest.mark.spec("WEB-VIEW-3")
@pytest.mark.parametrize(
    "bad_area",
    [
        {"type": "Point", "coordinates": [14.4, 50.0]},
        {"type": "Polygon", "coordinates": [[[14.4, 50.0], [14.5, 50.0], [14.4, 50.0]]]},
        {"type": "Polygon", "coordinates": [[[14.4, 50.0], [14.5, 50.0], [14.5, 50.1], [14.4, 50.1]]]},
        {"type": "Polygon", "coordinates": [[[194.4, 50.0], [14.5, 50.0], [14.5, 50.1], [194.4, 50.0]]]},
    ],
    ids=["not-polygon", "too-few-points", "not-closed", "out-of-range"],
)
def test_area_must_be_a_closed_polygon(owner_client, paired_device, bad_area):
    assert create_view(owner_client, area=bad_area).status_code == 422


@pytest.mark.spec("WEB-VIEW-2")
@pytest.mark.spec("REQ-WEB-3")
def test_view_shows_public_points_inside_the_area_of_all_owners(client, owner_client, public_points):
    create_view(owner_client)

    view_answer = client.get("/api/v1/views/kodanska-group").json()

    assert view_answer["title"] == "Kodaňská"
    assert view_answer["area"] == KODANSKA_AREA
    assert {point["name"] for point in view_answer["counting_points"]} == {"Inside own", "Inside other"}


@pytest.mark.spec("WEB-VIEW-1")
def test_view_owner_changes_and_deletes_the_view(owner_client, paired_device):
    create_view(owner_client)

    patch_response = owner_client.patch(
        "/api/v1/me/views/kodanska-group", data={"title": "Kodaňská street"}, content_type="application/json"
    )
    delete_response = owner_client.delete("/api/v1/me/views/kodanska-group")

    assert patch_response.json()["title"] == "Kodaňská street"
    assert delete_response.status_code == 204
    assert not LocalView.objects.exists()


@pytest.mark.spec("WEB-VIEW-1")
def test_other_users_cannot_change_a_view(owner_client, stranger_client, paired_device):
    create_view(owner_client)

    assert stranger_client.delete("/api/v1/me/views/kodanska-group").status_code == 404
    assert LocalView.objects.exists()


@pytest.mark.spec("WEB-VIEW-1")
def test_owner_lists_own_views(owner_client, paired_device):
    create_view(owner_client)

    assert [view["slug"] for view in owner_client.get("/api/v1/me/views").json()["views"]] == ["kodanska-group"]


@pytest.mark.spec("WEB-VIEW-1")
def test_unknown_view_is_not_found(client, db):
    assert client.get("/api/v1/views/nowhere").status_code == 404
