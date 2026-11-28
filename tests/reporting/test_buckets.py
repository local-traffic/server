import json
from pathlib import Path

import pytest
import time_machine

from devices.models import Zone
from measurements.models import CountBucket, CountBucketConflict
from reporting.envelope import REPORTED_CLASSES
from tests.report_bodies import (
    count_bucket,
    hash_zone_set,
    line_zone,
    polygon_zone,
    post_buckets,
    post_zone_set,
)

ZONES = [line_zone("Main"), polygon_zone("Area")]
ZONES_HASH = hash_zone_set(ZONES, {"width": 1280, "height": 720})
WINDOW_START = "2026-11-05T14:25:00Z"
SERVER_TIME = "2026-11-05T14:31:30Z"


@pytest.fixture
def device_with_zones(client, paired_device, device_token):
    assert post_zone_set(client, device_token, ZONES, "2026-11-05T14:00:00Z").status_code == 200
    return paired_device


@pytest.fixture(autouse=True)
def frozen_server_time():
    with time_machine.travel(SERVER_TIME, tick=False):
        yield


def assert_rejected(bucket_response, http_status: int, error_code: str):
    assert bucket_response.status_code == http_status
    assert bucket_response.json()["error"] == error_code
    assert not CountBucket.objects.exists()


@pytest.mark.spec("SR-63")
def test_buckets_are_stored_and_linked_to_their_zone(client, device_with_zones, device_token):
    buckets = [
        count_bucket("Main", ZONES_HASH, WINDOW_START, {"in": {"car": 12}, "out": {"truck": 1}}),
        count_bucket("Area", ZONES_HASH, WINDOW_START, {"zone_enter": {"car": 4}}),
    ]

    bucket_response = post_buckets(client, device_token, buckets)

    assert bucket_response.status_code == 200
    assert bucket_response.json() | {"server_time": None} == {
        "accepted": 2,
        "duplicates": 0,
        "conflicts": 0,
        "zone_sets_stored": 0,
        "server_time": None,
        "device_status": "active",
        "notice": None,
    }
    main_bucket = CountBucket.objects.get(zone_name="Main")
    assert main_bucket.zone == Zone.objects.get(name="Main")
    assert main_bucket.counts == {"in": {"car": 12}, "out": {"truck": 1}}
    assert main_bucket.observed_s == 300
    assert main_bucket.start.isoformat() == "2026-11-05T14:25:00+00:00"
    assert main_bucket.report_request.endpoint == "buckets"


@pytest.mark.spec("SR-63")
def test_more_than_288_buckets_are_too_many(client, device_with_zones, device_token):
    too_many_buckets = [count_bucket("Main", ZONES_HASH, WINDOW_START)] * 289

    assert_rejected(post_buckets(client, device_token, too_many_buckets), 413, "too_many_buckets")


@pytest.mark.spec("SR-63")
@pytest.mark.parametrize("unaligned_start", ["2026-11-05T14:26:00Z", "2026-11-05T14:25:00.500Z"])
def test_start_not_aligned_to_five_minutes_is_invalid(client, device_with_zones, device_token, unaligned_start):
    misaligned_bucket = count_bucket("Main", ZONES_HASH, unaligned_start)

    assert_rejected(post_buckets(client, device_token, [misaligned_bucket]), 400, "invalid_field")


@pytest.mark.spec("SR-63")
def test_duration_other_than_300_is_invalid(client, device_with_zones, device_token):
    hourly_bucket = count_bucket("Main", ZONES_HASH, "2026-11-05T14:00:00Z") | {"duration_s": 3600}

    assert_rejected(post_buckets(client, device_token, [hourly_bucket]), 400, "invalid_field")


@pytest.mark.spec("SR-63")
def test_start_more_than_five_minutes_in_the_future_is_invalid(client, device_with_zones, device_token):
    future_bucket = count_bucket("Main", ZONES_HASH, "2026-11-05T14:40:00Z")

    assert_rejected(post_buckets(client, device_token, [future_bucket]), 400, "invalid_field")


@pytest.mark.spec("SR-63")
@pytest.mark.parametrize("observed_s", [-1, 301, 12.5])
def test_observed_seconds_outside_the_window_are_invalid(client, device_with_zones, device_token, observed_s):
    bucket = count_bucket("Main", ZONES_HASH, WINDOW_START, observed_s=observed_s)

    assert_rejected(post_buckets(client, device_token, [bucket]), 400, "invalid_field")


@pytest.mark.spec("SR-63")
def test_empty_bucket_with_partial_observation_is_valid(client, device_with_zones, device_token):
    quiet_bucket = count_bucket("Main", ZONES_HASH, WINDOW_START, counts={}, observed_s=0)

    assert post_buckets(client, device_token, [quiet_bucket]).json()["accepted"] == 1


@pytest.mark.spec("SR-63")
@pytest.mark.parametrize(
    ("zone_name", "wrong_counts"),
    [
        ("Main", {"zone_enter": {"car": 1}}),
        ("Area", {"in": {"car": 1}}),
        ("Main", {"sideways": {"car": 1}}),
        ("Main", {"in": {"car": -1}}),
        ("Main", {"in": {"": 1}}),
        ("Main", {"in": {"c" * 33: 1}}),
        ("Main", {"in": {"car": 1.5}}),
    ],
    ids=["polygon-key-on-line", "line-key-on-polygon", "unknown-key", "negative", "empty-class", "long-class", "float"],
)
def test_counts_must_fit_the_zone_type(client, device_with_zones, device_token, zone_name, wrong_counts):
    wrong_bucket = count_bucket(zone_name, ZONES_HASH, WINDOW_START, wrong_counts)

    assert_rejected(post_buckets(client, device_token, [wrong_bucket]), 400, "invalid_field")


@pytest.mark.spec("SR-63")
def test_unknown_zone_set_asks_for_the_zones_first(client, device_with_zones, device_token):
    unknown_set_bucket = count_bucket("Main", "sha256:unknown", WINDOW_START)

    assert_rejected(post_buckets(client, device_token, [unknown_set_bucket]), 409, "unknown_zone_set")


@pytest.mark.spec("SR-63")
def test_zone_name_not_in_its_zone_set_is_invalid(client, device_with_zones, device_token):
    stray_bucket = count_bucket("Nowhere", ZONES_HASH, WINDOW_START)

    assert_rejected(post_buckets(client, device_token, [stray_bucket]), 400, "invalid_field")


@pytest.mark.spec("SR-63")
def test_zone_set_of_another_device_is_unknown(client, device_with_zones, device_token, device_owner):
    from devices.models import Device
    from tests.device_tokens import SimulatedDeviceToken

    other_device_token = SimulatedDeviceToken()
    Device.objects.create_paired(owner=device_owner, name="Other", token_hash=other_device_token.token_hash)
    foreign_bucket = count_bucket("Main", ZONES_HASH, WINDOW_START)

    assert_rejected(post_buckets(client, other_device_token, [foreign_bucket]), 409, "unknown_zone_set")


@pytest.mark.spec("SR-63")
def test_resent_bucket_is_a_duplicate(client, device_with_zones, device_token):
    bucket = count_bucket("Main", ZONES_HASH, WINDOW_START)
    post_buckets(client, device_token, [bucket])

    resend_response = post_buckets(client, device_token, [bucket])

    assert resend_response.json()["accepted"] == 0
    assert resend_response.json()["duplicates"] == 1
    assert CountBucket.objects.count() == 1


@pytest.mark.spec("SR-63")
@pytest.mark.spec("SR-81")
def test_bucket_with_other_counts_for_the_same_key_keeps_the_first(client, device_with_zones, device_token):
    post_buckets(client, device_token, [count_bucket("Main", ZONES_HASH, WINDOW_START)])
    changed_bucket = count_bucket("Main", ZONES_HASH, WINDOW_START, {"in": {"car": 99}})

    conflict_response = post_buckets(client, device_token, [changed_bucket])

    assert conflict_response.json()["conflicts"] == 1
    assert CountBucket.objects.get().counts == {"in": {"car": 3}}
    assert CountBucketConflict.objects.get().counts == {"in": {"car": 99}}


@pytest.mark.spec("SR-63")
def test_one_invalid_bucket_rejects_the_whole_request(client, device_with_zones, device_token):
    buckets = [count_bucket("Main", ZONES_HASH, WINDOW_START), count_bucket("Nowhere", ZONES_HASH, WINDOW_START)]

    assert_rejected(post_buckets(client, device_token, buckets), 400, "invalid_field")


@pytest.mark.spec("SR-89")
def test_backlog_after_a_rename_lands_on_the_old_zone(client, device_with_zones, device_token):
    renamed_zones = [line_zone("Main Crossing"), polygon_zone("Area")]
    post_zone_set(client, device_token, renamed_zones, "2026-11-05T14:20:00Z")

    post_buckets(client, device_token, [count_bucket("Main", ZONES_HASH, "2026-11-05T14:15:00Z")])

    assert CountBucket.objects.get().zone == Zone.objects.get(name="Main")


@pytest.mark.spec("SR-89")
def test_name_that_came_back_within_a_window_resolves_to_the_newer_zone(client, device_with_zones, device_token):
    post_zone_set(client, device_token, [polygon_zone("Area")], "2026-11-05T14:21:00Z")
    post_zone_set(client, device_token, ZONES, "2026-11-05T14:23:00Z")

    post_buckets(client, device_token, [count_bucket("Main", ZONES_HASH, "2026-11-05T14:20:00Z")])

    assert CountBucket.objects.get().zone == Zone.objects.get(name="Main", ended_at=None)


@pytest.mark.spec("SR-89")
def test_window_before_the_zone_existed_is_invalid(client, device_with_zones, device_token):
    early_bucket = count_bucket("Main", ZONES_HASH, "2026-11-05T13:00:00Z")

    assert_rejected(post_buckets(client, device_token, [early_bucket]), 400, "invalid_field")


SPEED_HISTOGRAM = {"in": {"car": [0, 0, 0, 0, 0, 0, 1, 4, 5, 2]}}
NOISE_HISTOGRAM = {"in": {"car": [0] * 12 + [2, 7, 3]}}


def measured_bucket(speed_histogram=SPEED_HISTOGRAM, noise_histogram=NOISE_HISTOGRAM, zone_name="Main") -> dict:
    return count_bucket(zone_name, ZONES_HASH, WINDOW_START, {"in": {"car": 12}}) | {
        "speed_histogram": speed_histogram,
        "noise_histogram": noise_histogram,
    }


@pytest.mark.spec("SR-70")
@pytest.mark.spec("SR-71")
def test_speed_and_noise_histograms_are_stored(client, device_with_zones, device_token):
    assert post_buckets(client, device_token, [measured_bucket()]).json()["accepted"] == 1

    stored_bucket = CountBucket.objects.get()
    assert stored_bucket.speed_histogram == SPEED_HISTOGRAM
    assert stored_bucket.noise_histogram == NOISE_HISTOGRAM


@pytest.mark.spec("SR-70")
@pytest.mark.spec("SR-71")
def test_bucket_without_histograms_stores_not_measured(client, device_with_zones, device_token):
    post_buckets(client, device_token, [count_bucket("Main", ZONES_HASH, WINDOW_START)])

    stored_bucket = CountBucket.objects.get()
    assert stored_bucket.speed_histogram is None
    assert stored_bucket.noise_histogram is None


@pytest.mark.spec("SR-70")
@pytest.mark.spec("SR-71")
@pytest.mark.parametrize(
    "bad_bucket",
    [
        measured_bucket(speed_histogram={"in": {"car": [0] * 41}}),
        measured_bucket(noise_histogram={"in": {"car": [0] * 31}}),
        measured_bucket(speed_histogram={"in": {"car": [1, -1]}}),
        measured_bucket(speed_histogram={"in": {"car": [1.5]}}),
        measured_bucket(speed_histogram={"zone_enter": {"car": [1]}}),
        measured_bucket(noise_histogram={"in": {"": [1]}}),
        measured_bucket(speed_histogram={"in": [1, 2]}),
    ],
    ids=["too-many-speed-bins", "too-many-noise-bins", "negative", "fraction", "wrong-key", "empty-class", "no-class"],
)
def test_invalid_histograms_reject_the_request(client, device_with_zones, device_token, bad_bucket):
    assert_rejected(post_buckets(client, device_token, [bad_bucket]), 400, "invalid_field")


@pytest.mark.spec("SR-70")
@pytest.mark.spec("SR-71")
def test_same_bucket_with_other_histograms_is_a_conflict(client, device_with_zones, device_token):
    post_buckets(client, device_token, [measured_bucket()])

    repeated_response = post_buckets(client, device_token, [measured_bucket()])
    changed_response = post_buckets(client, device_token, [measured_bucket(speed_histogram={"in": {"car": [0, 12]}})])

    assert repeated_response.json()["duplicates"] == 1
    assert changed_response.json()["conflicts"] == 1
    assert CountBucketConflict.objects.get().speed_histogram == {"in": {"car": [0, 12]}}


@pytest.mark.spec("SR-135")
@pytest.mark.parametrize("non_traffic_class", ["cat", "umbrella", "handbag", "Car"])
def test_class_name_other_than_a_road_user_or_unknown_is_invalid(
    client, device_with_zones, device_token, non_traffic_class
):
    bucket = count_bucket("Main", ZONES_HASH, WINDOW_START, {"in": {non_traffic_class: 1}})

    assert_rejected(post_buckets(client, device_token, [bucket]), 400, "invalid_field")


@pytest.mark.spec("SR-135")
def test_reported_classes_match_the_shared_contract():
    contract_classes = json.loads((Path(__file__).parent.parent / "contract" / "reported_classes.json").read_text())

    assert tuple(contract_classes) == REPORTED_CLASSES


@pytest.mark.spec("SR-135")
def test_detections_of_other_classes_are_accepted_as_unknown(client, device_with_zones, device_token):
    bucket = count_bucket("Main", ZONES_HASH, WINDOW_START, {"in": {"car": 2, "unknown": 1}})

    assert post_buckets(client, device_token, [bucket]).status_code == 200
    assert CountBucket.objects.get().counts == {"in": {"car": 2, "unknown": 1}}
