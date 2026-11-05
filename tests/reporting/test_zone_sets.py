import pytest

from reporting.models import ZoneSet, ZoneSetActivation
from tests.device_signing import post_signed_json
from tests.report_bodies import build_zone_set_body, line_zone, polygon_zone, post_zone_set

FIRST_ACTIVATION = "2026-11-05T14:00:00Z"
LATER_ACTIVATION = "2026-11-05T15:00:00Z"


def assert_invalid_zone_set(zone_set_response):
    assert zone_set_response.status_code == 400
    assert zone_set_response.json()["error"] == "invalid_field"


@pytest.mark.spec("RPT-ZON-5")
def test_new_zone_set_is_stored(client, paired_device, device_key):
    zone_set_response = post_zone_set(client, paired_device, device_key, [line_zone("Main")], FIRST_ACTIVATION)

    assert zone_set_response.status_code == 200
    assert zone_set_response.json()["stored"] is True
    assert zone_set_response.json()["device_status"] == "active"
    stored_zone_set = ZoneSet.objects.get()
    assert stored_zone_set.zones[0]["name"] == "Main"
    assert stored_zone_set.frame == {"width": 1280, "height": 720}


@pytest.mark.spec("RPT-ZON-1")
@pytest.mark.parametrize(
    "invalid_zones",
    [
        [line_zone("Main"), line_zone("Main", geometry=((0.1, 0.1), (0.2, 0.2)))],
        [line_zone("")],
        [line_zone("x" * 101)],
        [line_zone("Main", geometry=((0.1, 0.1), (0.2, 0.2), (0.3, 0.3)))],
        [polygon_zone("Area", geometry=((0.1, 0.1), (0.2, 0.2)))],
        [line_zone("Main", geometry=((0.1, 0.1), (1.2, 0.2)))],
        [{"name": "Main", "type": "circle", "geometry": [[0.1, 0.1]], "trigger_classes": None}],
        [polygon_zone("Area", geometry=[(0.5, index / 200) for index in range(101)])],
    ],
    ids=[
        "duplicate-name",
        "empty-name",
        "long-name",
        "line-3-points",
        "polygon-2-points",
        "outside-frame",
        "type",
        "101-points",
    ],
)
def test_invalid_zone_set_is_rejected(client, paired_device, device_key, invalid_zones):
    assert_invalid_zone_set(post_zone_set(client, paired_device, device_key, invalid_zones, FIRST_ACTIVATION))
    assert not ZoneSet.objects.exists()


@pytest.mark.spec("RPT-ZON-1")
def test_zone_set_without_zones_is_valid(client, paired_device, device_key):
    assert post_zone_set(client, paired_device, device_key, [], FIRST_ACTIVATION).status_code == 200


@pytest.mark.spec("RPT-ZON-2")
def test_same_zone_set_and_time_again_is_a_duplicate(client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], FIRST_ACTIVATION)

    repeated_response = post_zone_set(client, paired_device, device_key, [line_zone("Main")], FIRST_ACTIVATION)

    assert repeated_response.status_code == 200
    assert repeated_response.json()["stored"] is False
    assert ZoneSetActivation.objects.count() == 1


@pytest.mark.spec("RPT-ZON-2")
def test_returning_to_an_earlier_zone_set_adds_an_activation(client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], FIRST_ACTIVATION)
    post_zone_set(client, paired_device, device_key, [line_zone("Other")], "2026-11-05T14:30:00Z")

    back_response = post_zone_set(client, paired_device, device_key, [line_zone("Main")], LATER_ACTIVATION)

    assert back_response.json()["stored"] is True
    assert ZoneSet.objects.count() == 2
    assert ZoneSetActivation.objects.count() == 3


@pytest.mark.spec("RPT-ZON-2")
def test_same_hash_with_other_content_is_a_conflict(client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], FIRST_ACTIVATION)
    conflicting_body = build_zone_set_body(paired_device.id, [line_zone("Main")], LATER_ACTIVATION)
    conflicting_body["zones"] = [line_zone("Renamed")]

    conflict_response = post_signed_json(client, "zones", conflicting_body, device_key, paired_device.id)

    assert conflict_response.status_code == 409
    assert conflict_response.json()["error"] == "zone_set_conflict"


@pytest.mark.spec("RPT-ZON-3")
def test_activation_older_than_the_latest_is_out_of_order(client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], LATER_ACTIVATION)

    late_response = post_zone_set(client, paired_device, device_key, [line_zone("Other")], FIRST_ACTIVATION)

    assert late_response.status_code == 409
    assert late_response.json()["error"] == "zone_set_out_of_order"
