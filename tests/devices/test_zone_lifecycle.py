import pytest

from devices.models import CountingPoint, Device, Zone, ZoneChange
from tests.report_bodies import line_zone, polygon_zone, post_zone_set

FIRST_ACTIVATION = "2026-11-05T14:00:00Z"
SECOND_ACTIVATION = "2026-11-05T15:00:00Z"


def activate_zone_sets(client, device, device_key, *zone_sets: list[dict]) -> None:
    activation_times = [FIRST_ACTIVATION, SECOND_ACTIVATION, "2026-11-05T16:00:00Z"]
    for zones, active_from in zip(zone_sets, activation_times, strict=False):
        assert post_zone_set(client, device, device_key, zones, active_from).status_code == 200


def change_kinds_of(zone_name: str) -> list[str]:
    return list(ZoneChange.objects.filter(zone__name=zone_name).values_list("kind", flat=True))


@pytest.mark.spec("ZONE-NEW-1")
@pytest.mark.spec("RPT-ZON-4")
def test_first_zone_set_creates_a_zone_and_an_unplaced_counting_point_per_name(client, paired_device, device_key):
    activate_zone_sets(client, paired_device, device_key, [line_zone("Main"), polygon_zone("Area")])

    main_zone = Zone.objects.get(name="Main")
    assert main_zone.type == "line"
    assert main_zone.active_from.isoformat() == "2026-11-05T14:00:00+00:00"
    assert main_zone.ended_at is None
    assert main_zone.counting_point.name == "Main"
    assert main_zone.counting_point.lat is None
    assert CountingPoint.objects.count() == 2


@pytest.mark.spec("ZONE-NEW-1")
@pytest.mark.spec("ZONE-END-1")
def test_rename_ends_the_old_zone_and_starts_a_new_one(client, paired_device, device_key):
    activate_zone_sets(client, paired_device, device_key, [line_zone("Main")], [line_zone("Main Crossing")])

    old_zone = Zone.objects.get(name="Main")
    assert old_zone.ended_at.isoformat() == "2026-11-05T15:00:00+00:00"
    assert old_zone.counting_point.ended_at == old_zone.ended_at
    new_zone = Zone.objects.get(name="Main Crossing")
    assert new_zone.counting_point != old_zone.counting_point


@pytest.mark.spec("ZONE-TYPE-1")
def test_type_change_ends_the_zone_and_starts_a_new_one(client, paired_device, device_key):
    activate_zone_sets(client, paired_device, device_key, [line_zone("Main")], [polygon_zone("Main")])

    assert Zone.objects.filter(name="Main").count() == 2
    assert Zone.objects.get(name="Main", type="line").ended_at is not None
    assert Zone.objects.get(name="Main", type="polygon").ended_at is None


@pytest.mark.spec("ZONE-SAME-1")
def test_unchanged_zone_continues_without_change_records(client, paired_device, device_key):
    activate_zone_sets(client, paired_device, device_key, [line_zone("Main")], [line_zone("Main"), line_zone("B")])

    assert Zone.objects.filter(name="Main").count() == 1
    assert not ZoneChange.objects.exists()


@pytest.mark.spec("ZONE-CHG-1")
def test_small_move_records_a_change_marker_only(client, paired_device, device_key):
    paired_device.badge = Device.Badge.VERIFIED
    paired_device.save()
    nudged_line = line_zone("Main", geometry=((0.21, 0.5), (0.81, 0.5)))

    activate_zone_sets(client, paired_device, device_key, [line_zone("Main")], [nudged_line])

    assert change_kinds_of("Main") == ["moved"]
    assert not Zone.objects.get(name="Main").counting_point.needs_check
    paired_device.refresh_from_db()
    assert paired_device.badge == Device.Badge.VERIFIED


@pytest.mark.spec("ZONE-CHG-2")
@pytest.mark.spec("REQ-TRUST-4")
def test_large_move_needs_a_check_and_drops_verified(client, paired_device, device_key):
    paired_device.badge = Device.Badge.VERIFIED
    paired_device.save()
    moved_line = line_zone("Main", geometry=((0.2, 0.7), (0.8, 0.7)))

    activate_zone_sets(client, paired_device, device_key, [line_zone("Main")], [moved_line])

    assert change_kinds_of("Main") == ["moved_a_lot"]
    assert Zone.objects.get(name="Main").counting_point.needs_check
    paired_device.refresh_from_db()
    assert paired_device.badge == Device.Badge.NEW


@pytest.mark.spec("ZONE-CHG-3")
def test_flipped_line_needs_a_check(client, paired_device, device_key):
    flipped_line = line_zone("Main", geometry=((0.8, 0.5), (0.2, 0.5)))

    activate_zone_sets(client, paired_device, device_key, [line_zone("Main")], [flipped_line])

    assert change_kinds_of("Main") == ["flipped"]
    assert Zone.objects.get(name="Main").counting_point.needs_check


@pytest.mark.spec("ZONE-CHG-2")
def test_flagged_device_stays_flagged_after_a_large_move(client, paired_device, device_key):
    paired_device.badge = Device.Badge.FLAGGED
    paired_device.save()
    moved_line = line_zone("Main", geometry=((0.2, 0.7), (0.8, 0.7)))

    activate_zone_sets(client, paired_device, device_key, [line_zone("Main")], [moved_line])

    paired_device.refresh_from_db()
    assert paired_device.badge == Device.Badge.FLAGGED


@pytest.mark.spec("ZONE-CHG-4")
def test_changed_classes_are_recorded(client, paired_device, device_key):
    cars_only = line_zone("Main", trigger_classes=["car"])

    activate_zone_sets(client, paired_device, device_key, [line_zone("Main")], [cars_only])

    assert change_kinds_of("Main") == ["classes"]
    assert ZoneChange.objects.get().detail == {"old": None, "new": ["car"]}


@pytest.mark.spec("ZONE-CHG-4")
def test_same_classes_in_another_order_are_no_change(client, paired_device, device_key):
    activate_zone_sets(
        client,
        paired_device,
        device_key,
        [line_zone("Main", trigger_classes=["car", "bus"])],
        [line_zone("Main", trigger_classes=["bus", "car"])],
    )

    assert not ZoneChange.objects.exists()


@pytest.mark.spec("ZONE-CHG-5")
def test_frame_size_change_is_recorded_on_every_continuing_zone(client, paired_device, device_key):
    zones = [line_zone("Main"), polygon_zone("Area")]
    post_zone_set(client, paired_device, device_key, zones, FIRST_ACTIVATION)

    post_zone_set(client, paired_device, device_key, zones, SECOND_ACTIVATION, frame={"width": 640, "height": 480})

    assert change_kinds_of("Main") == ["frame"]
    assert change_kinds_of("Area") == ["frame"]


@pytest.mark.spec("ZONE-END-1")
def test_zone_returning_after_a_gap_is_a_new_zone(client, paired_device, device_key):
    activate_zone_sets(client, paired_device, device_key, [line_zone("Main")], [], [line_zone("Main")])

    assert Zone.objects.filter(name="Main").count() == 2
    assert Zone.objects.filter(name="Main", ended_at=None).count() == 1
