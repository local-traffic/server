from datetime import datetime

from devices.models import CountingPoint, Device, Zone, ZoneChange
from devices.zone_geometry import classify_geometry_change

SIGNIFICANT_GEOMETRY_CHANGES = {ZoneChange.Kind.MOVED_A_LOT, ZoneChange.Kind.FLIPPED}


def zones_by_name(zone_definitions: list[dict]) -> dict[str, dict]:
    return {zone_definition["name"]: zone_definition for zone_definition in zone_definitions}


def counted_classes(zone_definition: dict) -> frozenset[str] | None:
    trigger_classes = zone_definition["trigger_classes"]
    return None if trigger_classes is None else frozenset(trigger_classes)


def alive_zone(device: Device, zone_name: str) -> Zone:
    return Zone.objects.get(device=device, name=zone_name, ended_at=None)


def start_zone(device: Device, zone_definition: dict, active_from: datetime) -> None:
    counting_point = CountingPoint.objects.create(device=device, name=zone_definition["name"])
    Zone.objects.create(
        device=device,
        counting_point=counting_point,
        name=zone_definition["name"],
        type=zone_definition["type"],
        active_from=active_from,
    )


def end_zone(device: Device, zone_name: str, ended_at: datetime) -> None:
    ending_zone = alive_zone(device, zone_name)
    ending_zone.ended_at = ended_at
    ending_zone.save(update_fields=["ended_at"])
    counting_point = ending_zone.counting_point
    if not counting_point.zones.filter(ended_at=None).exists():
        counting_point.ended_at = ended_at
        counting_point.save(update_fields=["ended_at"])


def detect_zone_changes(old_zone: dict, new_zone: dict, old_frame: dict, new_frame: dict) -> dict[str, dict]:
    detected_changes = {}
    geometry_change = classify_geometry_change(new_zone["type"], old_zone["geometry"], new_zone["geometry"], new_frame)
    if geometry_change:
        detected_changes[geometry_change] = {"old": old_zone["geometry"], "new": new_zone["geometry"]}
    if counted_classes(old_zone) != counted_classes(new_zone):
        detected_changes[ZoneChange.Kind.CLASSES] = {
            "old": old_zone["trigger_classes"],
            "new": new_zone["trigger_classes"],
        }
    if old_frame != new_frame:
        detected_changes[ZoneChange.Kind.FRAME] = {"old": old_frame, "new": new_frame}
    return detected_changes


def require_new_check(device: Device, counting_point: CountingPoint) -> None:
    counting_point.needs_check = True
    counting_point.save(update_fields=["needs_check"])
    if device.badge == Device.Badge.VERIFIED:
        device.badge = Device.Badge.NEW
        device.save(update_fields=["badge"])


def record_zone_changes(device: Device, continuing_zone: Zone, detected_changes: dict[str, dict], activation) -> None:
    for change_kind, change_detail in detected_changes.items():
        ZoneChange.objects.create(
            zone=continuing_zone, zone_set_activation=activation, kind=change_kind, detail=change_detail
        )
    if SIGNIFICANT_GEOMETRY_CHANGES & detected_changes.keys():
        require_new_check(device, continuing_zone.counting_point)


def apply_zone_set_activation(device: Device, previous_zone_set, activation) -> None:
    previous_zones = zones_by_name(previous_zone_set.zones) if previous_zone_set else {}
    previous_frame = previous_zone_set.frame if previous_zone_set else None
    new_zone_set = activation.zone_set
    for zone_name, new_zone in zones_by_name(new_zone_set.zones).items():
        old_zone = previous_zones.pop(zone_name, None)
        if old_zone is not None and old_zone["type"] == new_zone["type"]:
            detected_changes = detect_zone_changes(old_zone, new_zone, previous_frame, new_zone_set.frame)
            record_zone_changes(device, alive_zone(device, zone_name), detected_changes, activation)
            continue
        if old_zone is not None:
            end_zone(device, zone_name, activation.active_from)
        start_zone(device, new_zone, activation.active_from)
    for ended_zone_name in previous_zones:
        end_zone(device, ended_zone_name, activation.active_from)
