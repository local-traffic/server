import pytest
import time_machine
from django.core.cache import cache

from devices.models import Zone
from tests.report_bodies import count_bucket, hash_zone_set, line_zone, polygon_zone, post_buckets, post_zone_set

FRAME = {"width": 1280, "height": 720}
ZONES = [line_zone("Main"), polygon_zone("Area")]
RENAMED_ZONES = [line_zone("Main Crossing"), polygon_zone("Area")]
NOW = "2026-11-05T16:00:00Z"


@pytest.fixture(autouse=True)
def fresh_cache_and_time():
    cache.clear()
    with time_machine.travel(NOW, tick=False):
        yield


@pytest.fixture
def public_device(client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, ZONES, "2026-11-05T13:00:00Z")
    paired_device.is_public = True
    paired_device.save()
    for zone in Zone.objects.all():
        point = zone.counting_point
        point.lat, point.lon, point.in_bearing_deg = 50.07, 14.45, 90
        point.save()
    return paired_device


def report_buckets(client, device, device_key, zones, buckets_by_zone_and_start):
    zones_hash = hash_zone_set(zones, FRAME)
    buckets = [
        count_bucket(zone_name, zones_hash, start, counts, observed_s)
        for (zone_name, start), (counts, observed_s) in buckets_by_zone_and_start.items()
    ]
    assert post_buckets(client, device, device_key, buckets).status_code == 200


def main_point_id() -> int:
    return Zone.objects.get(name="Main").counting_point_id


def fetch_counts(api_client, point_id: int, **query):
    query = {"from": "2026-11-05T14:00:00Z", "to": "2026-11-05T15:00:00Z", "step": "5m"} | query
    return api_client.get(f"/api/v1/counting_points/{point_id}/counts", query)


@pytest.mark.spec("ZONE-VIS-1")
def test_map_shows_placed_points_of_public_devices(client, public_device):
    map_points = client.get("/api/v1/map/counting_points").json()["counting_points"]

    assert {point["name"] for point in map_points} == {"Main", "Area"}
    main_point = next(point for point in map_points if point["name"] == "Main")
    assert main_point | {"id": None} == {
        "id": None,
        "name": "Main",
        "lat": 50.07,
        "lon": 14.45,
        "in_bearing_deg": 90.0,
        "in_label": "",
        "out_label": "",
        "zone_type": "line",
        "device_id": public_device.id,
        "badge": "new",
        "ended_at": None,
    }


@pytest.mark.spec("ZONE-VIS-1")
@pytest.mark.parametrize("hiding_change", ["private", "unplaced", "needs_check"])
def test_map_hides_points_that_are_not_public(client, public_device, hiding_change):
    main_point = Zone.objects.get(name="Main").counting_point
    if hiding_change == "private":
        public_device.is_public = False
        public_device.save()
    if hiding_change == "unplaced":
        main_point.lat = None
        main_point.save()
    if hiding_change == "needs_check":
        main_point.needs_check = True
        main_point.save()

    map_names = {point["name"] for point in client.get("/api/v1/map/counting_points").json()["counting_points"]}

    assert "Main" not in map_names


@pytest.mark.spec("PAIR-BLK-1")
@pytest.mark.spec("WEB-AUTH-1")
def test_blocked_device_disappears_from_every_public_endpoint(client, public_device):
    public_device.block()

    assert client.get("/api/v1/map/counting_points").json()["counting_points"] == []
    assert client.get(f"/api/v1/devices/{public_device.id}").status_code == 404
    assert fetch_counts(client, main_point_id()).status_code == 404


@pytest.mark.spec("WEB-AUTH-1")
def test_private_device_looks_missing_to_visitors(client, public_device):
    public_device.is_public = False
    public_device.save()

    assert client.get(f"/api/v1/devices/{public_device.id}").json()["error"] == "not_found"
    assert fetch_counts(client, main_point_id()).status_code == 404


@pytest.mark.spec("WEB-AUTH-1")
def test_owner_sees_the_private_device_page_and_counts(owner_client, public_device):
    public_device.is_public = False
    public_device.save()

    assert owner_client.get(f"/api/v1/devices/{public_device.id}").status_code == 200
    assert fetch_counts(owner_client, main_point_id()).status_code == 200


@pytest.mark.spec("WEB-PUB-1")
def test_device_page_lists_only_public_points_to_visitors(client, owner_client, public_device):
    area_point = Zone.objects.get(name="Area").counting_point
    area_point.lat = None
    area_point.save()

    visitor_view = client.get(f"/api/v1/devices/{public_device.id}").json()
    owner_view = owner_client.get(f"/api/v1/devices/{public_device.id}").json()

    assert visitor_view["name"] == "Kodaňská window"
    assert visitor_view["badge"] == "new"
    assert [point["name"] for point in visitor_view["counting_points"]] == ["Main"]
    assert {point["name"] for point in owner_view["counting_points"]} == {"Main", "Area"}


@pytest.mark.spec("WEB-CNT-1")
def test_counts_are_summed_to_steps_with_observed_time(client, public_device, device_key):
    report_buckets(
        client,
        public_device,
        device_key,
        ZONES,
        {
            ("Main", "2026-11-05T14:00:00Z"): ({"in": {"car": 2}}, 300),
            ("Main", "2026-11-05T14:05:00Z"): ({"in": {"car": 1, "bus": 1}, "out": {"car": 4}}, 120),
        },
    )

    counts_answer = fetch_counts(client, main_point_id(), step="1h").json()

    assert counts_answer["steps"] == [
        {
            "start": "2026-11-05T14:00:00.000Z",
            "counts": {"in": {"car": 3, "bus": 1}, "out": {"car": 4}},
            "observed_s": 420,
        }
    ]
    assert counts_answer["step_s"] == 3600


@pytest.mark.spec("WEB-CNT-1")
def test_steps_without_buckets_are_listed_as_not_observed(client, public_device, device_key):
    report_buckets(client, public_device, device_key, ZONES, {("Main", "2026-11-05T14:05:00Z"): ({}, 300)})

    counts_steps = fetch_counts(client, main_point_id(), to="2026-11-05T14:15:00Z").json()["steps"]

    assert [(step["start"][11:16], step["observed_s"]) for step in counts_steps] == [
        ("14:00", 0),
        ("14:05", 300),
        ("14:10", 0),
    ]


@pytest.mark.spec("WEB-CNT-2")
def test_daily_steps_follow_prague_midnight(client, public_device, device_key):
    with time_machine.travel("2026-11-07T00:00:00Z", tick=False):
        report_buckets(
            client,
            public_device,
            device_key,
            ZONES,
            {
                ("Main", "2026-11-05T22:55:00Z"): ({"in": {"car": 1}}, 300),
                ("Main", "2026-11-05T23:00:00Z"): ({"in": {"car": 5}}, 300),
            },
        )
        daily_steps = fetch_counts(
            client, main_point_id(), step="1d", **{"from": "2026-11-04T23:00:00Z", "to": "2026-11-06T23:00:00Z"}
        ).json()["steps"]

    assert [(step["start"], step["counts"]) for step in daily_steps] == [
        ("2026-11-04T23:00:00.000Z", {"in": {"car": 1}}),
        ("2026-11-05T23:00:00.000Z", {"in": {"car": 5}}),
    ]


@pytest.mark.spec("WEB-CNT-3")
@pytest.mark.parametrize(
    "bad_query",
    [
        {"step": "10m"},
        {"from": "2026-11-05"},
        {"to": "2026-11-05T13:00:00Z"},
        {"to": "2026-12-05T14:00:00Z"},
    ],
    ids=["unknown-step", "not-utc", "to-before-from", "too-many-steps"],
)
def test_invalid_count_query_is_rejected(client, public_device, bad_query):
    counts_response = fetch_counts(client, main_point_id(), **bad_query)

    assert counts_response.status_code == 422
    assert counts_response.json()["error"] == "invalid_field"


@pytest.mark.spec("ZONE-RES-2")
def test_merged_point_sums_both_zones_and_caps_observed_time(client, owner_client, public_device, device_key):
    report_buckets(
        client, public_device, device_key, ZONES, {("Main", "2026-11-05T14:10:00Z"): ({"in": {"car": 2}}, 180)}
    )
    post_zone_set(client, public_device, device_key, RENAMED_ZONES, "2026-11-05T14:13:00Z")
    report_buckets(
        client,
        public_device,
        device_key,
        RENAMED_ZONES,
        {("Main Crossing", "2026-11-05T14:10:00Z"): ({"in": {"car": 1}}, 180)},
    )
    renamed_point_id = Zone.objects.get(name="Main Crossing").counting_point_id
    owner_client.post(
        f"/api/v1/me/counting_points/{renamed_point_id}/merge",
        data={"into": main_point_id()},
        content_type="application/json",
    )

    counts_steps = fetch_counts(owner_client, main_point_id(), to="2026-11-05T14:15:00Z").json()["steps"]

    assert counts_steps[-1] == {"start": "2026-11-05T14:10:00.000Z", "counts": {"in": {"car": 3}}, "observed_s": 300}


@pytest.mark.spec("WEB-CNT-4")
def test_counts_list_the_zone_changes_in_range(client, owner_client, public_device, device_key):
    moved_zones = [line_zone("Main", geometry=((0.2, 0.8), (0.8, 0.8))), polygon_zone("Area")]
    post_zone_set(client, public_device, device_key, moved_zones, "2026-11-05T14:30:00Z")

    change_markers = fetch_counts(owner_client, main_point_id()).json()["changes"]

    assert change_markers == [{"at": "2026-11-05T14:30:00.000Z", "kind": "moved_a_lot"}]


@pytest.mark.spec("WEB-SPARK-1")
def test_sparklines_cover_the_last_two_hours_per_public_point(client, public_device, device_key):
    report_buckets(
        client,
        public_device,
        device_key,
        ZONES,
        {
            ("Main", "2026-11-05T15:50:00Z"): ({"in": {"car": 2, "bus": 1}, "out": {"car": 1}}, 300),
            ("Main", "2026-11-05T13:50:00Z"): ({"in": {"car": 9}}, 300),
        },
    )

    main_sparkline = client.get("/api/v1/map/sparklines").json()["sparklines"][str(main_point_id())]

    assert len(main_sparkline) == 24
    assert main_sparkline[0]["start"] == "2026-11-05T14:00:00.000Z"
    assert main_sparkline[-2] == {"start": "2026-11-05T15:50:00.000Z", "totals": {"in": 3, "out": 1}, "observed_s": 300}


@pytest.mark.spec("WEB-CACHE-1")
def test_map_answers_are_cached_for_a_minute(client, public_device):
    client.get("/api/v1/map/counting_points")
    public_device.is_public = False
    public_device.save()

    assert len(client.get("/api/v1/map/counting_points").json()["counting_points"]) == 2
    with time_machine.travel("2026-11-05T16:01:01Z", tick=False):
        assert client.get("/api/v1/map/counting_points").json()["counting_points"] == []


def fetch_distributions(api_client, point_id: int, **query):
    query = {"from": "2026-11-05T14:00:00Z", "to": "2026-11-05T15:00:00Z"} | query
    return api_client.get(f"/api/v1/counting_points/{point_id}/distributions", query)


def report_measured_buckets(client, device, device_key, histograms_by_start: dict) -> None:
    zones_hash = hash_zone_set(ZONES, FRAME)
    buckets = [
        count_bucket("Main", zones_hash, start, {"in": {"car": 9}, "out": {"car": 4}}) | histograms
        for start, histograms in histograms_by_start.items()
    ]
    assert post_buckets(client, device, device_key, buckets).status_code == 200


@pytest.mark.spec("WEB-DIST-1")
def test_distributions_sum_windows_and_classes_per_key(client, public_device, device_key):
    report_measured_buckets(
        client,
        public_device,
        device_key,
        {
            "2026-11-05T14:00:00Z": {
                "speed_histogram": {"in": {"car": [0, 2, 3], "bicycle": [1]}, "out": {"car": [0, 0, 0, 4]}},
                "noise_histogram": {"in": {"car": [0, 5]}},
            },
            "2026-11-05T14:05:00Z": {"speed_histogram": {"in": {"car": [0, 1, 0, 0, 1]}}},
            "2026-11-05T14:10:00Z": {},
            "2026-11-05T15:00:00Z": {"speed_histogram": {"in": {"car": [9]}}},
        },
    )

    distributions = fetch_distributions(client, main_point_id()).json()

    assert distributions == {
        "speed_bin_kmh": 5,
        "noise_bin_db": 5,
        "speeds": {"in": [1, 3, 3, 0, 1], "out": [0, 0, 0, 4]},
        "noise_levels": {"in": [0, 5]},
    }


@pytest.mark.spec("WEB-DIST-1")
def test_distributions_without_measurements_are_empty(client, public_device, device_key):
    report_measured_buckets(client, public_device, device_key, {"2026-11-05T14:00:00Z": {}})

    distributions = fetch_distributions(client, main_point_id()).json()

    assert distributions["speeds"] == {}
    assert distributions["noise_levels"] == {}


@pytest.mark.spec("WEB-AUTH-1")
def test_distributions_of_a_private_device_look_missing(client, owner_client, public_device):
    public_device.is_public = False
    public_device.save()

    assert fetch_distributions(client, main_point_id()).status_code == 404
    assert fetch_distributions(owner_client, main_point_id()).status_code == 200


@pytest.mark.spec("WEB-DIST-2")
@pytest.mark.parametrize(
    "bad_query",
    [{"from": "2026-11-05"}, {"to": "2026-11-05T13:00:00Z"}, {"from": "2025-10-01T00:00:00Z"}],
    ids=["not-utc", "to-before-from", "over-400-days"],
)
def test_invalid_distribution_query_is_rejected(client, public_device, bad_query):
    distributions_response = fetch_distributions(client, main_point_id(), **bad_query)

    assert distributions_response.status_code == 422
    assert distributions_response.json()["error"] == "invalid_field"
