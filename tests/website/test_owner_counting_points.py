import pytest

from devices.models import CountingPoint, Zone
from tests.report_bodies import line_zone, polygon_zone, post_zone_set


@pytest.fixture
def renamed_zone_device(client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, [line_zone("Main"), polygon_zone("Area")], "2026-11-05T14:00:00Z")
    post_zone_set(
        client, paired_device, device_key, [line_zone("Main Crossing"), polygon_zone("Area")], "2026-11-05T15:00:00Z"
    )
    return paired_device


def counting_point_of(zone_name: str) -> CountingPoint:
    return Zone.objects.get(name=zone_name).counting_point


def put_placement(api_client, counting_point: CountingPoint, **placement_fields):
    placement = {"lat": 50.07, "lon": 14.45, "in_bearing_deg": 90} | placement_fields
    return api_client.put(
        f"/api/v1/me/counting_points/{counting_point.id}/placement", data=placement, content_type="application/json"
    )


def post_merge(api_client, source_point: CountingPoint, target_point: CountingPoint):
    return api_client.post(
        f"/api/v1/me/counting_points/{source_point.id}/merge",
        data={"into": target_point.id},
        content_type="application/json",
    )


@pytest.mark.spec("WEB-DEV-5")
def test_owner_lists_counting_points_with_their_zones(owner_client, renamed_zone_device):
    listed_points = owner_client.get(f"/api/v1/me/devices/{renamed_zone_device.id}/counting_points").json()

    points_by_name = {point["name"]: point for point in listed_points["counting_points"]}
    assert set(points_by_name) == {"Main", "Main Crossing", "Area"}
    assert points_by_name["Main"]["ended_at"] == "2026-11-05T15:00:00.000Z"
    assert points_by_name["Main"]["zone_type"] == "line"
    assert points_by_name["Main"]["zones"][0]["name"] == "Main"


@pytest.mark.spec("ZONE-PLC-1")
def test_placement_is_stored_and_clears_the_check(owner_client, renamed_zone_device):
    counting_point = counting_point_of("Area")
    counting_point.needs_check = True
    counting_point.save()

    placement_response = put_placement(owner_client, counting_point, in_label="towards centre", out_label="out")

    assert placement_response.status_code == 200
    counting_point.refresh_from_db()
    assert (counting_point.lat, counting_point.lon, counting_point.in_bearing_deg) == (50.07, 14.45, 90)
    assert counting_point.in_label == "towards centre"
    assert not counting_point.needs_check


@pytest.mark.spec("ZONE-PLC-1")
@pytest.mark.parametrize(
    "invalid_placement",
    [{"lat": 91}, {"lon": -181}, {"in_bearing_deg": 360}, {"in_bearing_deg": -1}, {"in_label": "x" * 61}],
)
def test_placement_outside_the_ranges_is_invalid(owner_client, renamed_zone_device, invalid_placement):
    placement_response = put_placement(owner_client, counting_point_of("Area"), **invalid_placement)

    assert placement_response.status_code == 422
    assert placement_response.json()["error"] == "invalid_field"


@pytest.mark.spec("ZONE-PLC-2")
def test_flip_turns_the_arrow_and_swaps_the_labels(owner_client, renamed_zone_device):
    counting_point = counting_point_of("Area")
    put_placement(owner_client, counting_point, in_bearing_deg=270, in_label="north", out_label="south")
    counting_point.refresh_from_db()
    counting_point.needs_check = True
    counting_point.save()

    flip_response = owner_client.post(f"/api/v1/me/counting_points/{counting_point.id}/flip")

    assert flip_response.status_code == 200
    counting_point.refresh_from_db()
    assert counting_point.in_bearing_deg == 90
    assert (counting_point.in_label, counting_point.out_label) == ("south", "north")
    assert not counting_point.needs_check


@pytest.mark.spec("ZONE-MRG-1")
@pytest.mark.spec("ZONE-MRG-2")
def test_merge_moves_the_zones_and_deletes_the_source(owner_client, renamed_zone_device):
    old_point, new_point = counting_point_of("Main"), counting_point_of("Main Crossing")
    put_placement(owner_client, old_point)

    merge_response = post_merge(owner_client, new_point, old_point)

    assert merge_response.status_code == 200
    old_point.refresh_from_db()
    assert set(old_point.zones.values_list("name", flat=True)) == {"Main", "Main Crossing"}
    assert old_point.needs_check
    assert old_point.ended_at is None
    assert old_point.lat == 50.07
    assert not CountingPoint.objects.filter(pk=new_point.pk).exists()


@pytest.mark.spec("ZONE-MRG-1")
def test_merge_of_zones_alive_at_the_same_time_is_refused(owner_client, renamed_zone_device):
    merge_response = post_merge(owner_client, counting_point_of("Area"), counting_point_of("Main Crossing"))

    assert merge_response.status_code == 409


@pytest.mark.spec("ZONE-MRG-1")
def test_merge_of_a_line_into_a_polygon_is_refused(client, owner_client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, [polygon_zone("Area")], "2026-11-05T14:00:00Z")
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], "2026-11-05T15:00:00Z")

    merge_response = post_merge(owner_client, counting_point_of("Main"), counting_point_of("Area"))

    assert merge_response.status_code == 409


@pytest.mark.spec("ZONE-MRG-1")
def test_merge_with_a_point_of_another_device_is_refused(owner_client, renamed_zone_device, device_owner):
    from devices.models import Device

    other_device = Device.objects.create_paired(owner=device_owner, name="Other", public_key=b"o" * 32)
    foreign_point = CountingPoint.objects.create(device=other_device, name="Foreign")

    assert post_merge(owner_client, counting_point_of("Main Crossing"), foreign_point).status_code == 409


@pytest.mark.spec("ZONE-MRG-3")
def test_merge_candidates_are_the_points_that_could_take_it(owner_client, renamed_zone_device):
    candidates_response = owner_client.get(
        f"/api/v1/me/counting_points/{counting_point_of('Main Crossing').id}/merge_candidates"
    )

    assert [point["name"] for point in candidates_response.json()["counting_points"]] == ["Main"]


@pytest.mark.spec("ZONE-MRG-4")
def test_split_gives_the_zone_its_own_unplaced_point_again(owner_client, renamed_zone_device):
    old_point = counting_point_of("Main")
    put_placement(owner_client, old_point)
    post_merge(owner_client, counting_point_of("Main Crossing"), old_point)
    renamed_zone = Zone.objects.get(name="Main Crossing")

    split_response = owner_client.post(f"/api/v1/me/zones/{renamed_zone.id}/split")

    assert split_response.status_code == 200
    renamed_zone.refresh_from_db()
    assert renamed_zone.counting_point != old_point
    assert renamed_zone.counting_point.lat is None
    old_point.refresh_from_db()
    assert old_point.ended_at.isoformat() == "2026-11-05T15:00:00+00:00"


@pytest.mark.spec("ZONE-MRG-4")
def test_split_of_the_only_zone_is_refused(owner_client, renamed_zone_device):
    assert owner_client.post(f"/api/v1/me/zones/{Zone.objects.get(name='Area').id}/split").status_code == 409


@pytest.mark.spec("ZONE-MRG-5")
def test_other_users_cannot_place_merge_or_split(stranger_client, renamed_zone_device):
    old_point, new_point = counting_point_of("Main"), counting_point_of("Main Crossing")

    assert put_placement(stranger_client, old_point).status_code == 404
    assert post_merge(stranger_client, new_point, old_point).status_code == 404
    assert stranger_client.post(f"/api/v1/me/zones/{Zone.objects.get(name='Main').id}/split").status_code == 404


@pytest.mark.spec("ZONE-MRG-5")
def test_staff_can_merge(staff_client, renamed_zone_device):
    assert post_merge(staff_client, counting_point_of("Main Crossing"), counting_point_of("Main")).status_code == 200
