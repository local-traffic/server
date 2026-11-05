import hashlib
import json

from tests.device_signing import build_envelope, post_signed_json

DEFAULT_FRAME = {"width": 1280, "height": 720}


def line_zone(name: str, geometry=((0.2, 0.5), (0.8, 0.5)), trigger_classes=None) -> dict:
    return {
        "name": name,
        "type": "line",
        "geometry": [list(point) for point in geometry],
        "trigger_classes": trigger_classes,
    }


def polygon_zone(name: str, geometry=((0.1, 0.1), (0.3, 0.1), (0.3, 0.3), (0.1, 0.3)), trigger_classes=None) -> dict:
    return {
        "name": name,
        "type": "polygon",
        "geometry": [list(point) for point in geometry],
        "trigger_classes": trigger_classes,
    }


def hash_zone_set(zones: list[dict], frame: dict) -> str:
    canonical_zone_set = json.dumps({"frame": frame, "zones": zones}, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical_zone_set.encode()).hexdigest()


def build_zone_set_body(device_id: str, zones: list[dict], active_from: str, frame: dict = DEFAULT_FRAME) -> dict:
    return build_envelope(
        device_id, zone_set_hash=hash_zone_set(zones, frame), active_from=active_from, frame=frame, zones=zones
    )


def post_zone_set(client, device, device_key, zones: list[dict], active_from: str, frame: dict = DEFAULT_FRAME):
    zone_set_body = build_zone_set_body(device.id, zones, active_from, frame)
    return post_signed_json(client, "zones", zone_set_body, device_key, device.id)


def count_bucket(zone_name: str, zone_set_hash: str, start: str, counts=None, observed_s: int = 300) -> dict:
    return {
        "zone_name": zone_name,
        "zone_set_hash": zone_set_hash,
        "start": start,
        "duration_s": 300,
        "observed_s": observed_s,
        "counts": {"in": {"car": 3}} if counts is None else counts,
    }


def post_buckets(client, device, device_key, buckets: list[dict]):
    return post_signed_json(client, "buckets", build_envelope(device.id, buckets=buckets), device_key, device.id)
