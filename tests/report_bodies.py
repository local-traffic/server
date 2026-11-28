import hashlib
import json

from tests.device_tokens import build_envelope, post_device_json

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


def reported_zone_set(zones: list[dict], active_from: str, frame: dict = DEFAULT_FRAME) -> dict:
    return {"zone_set_hash": hash_zone_set(zones, frame), "active_from": active_from, "frame": frame, "zones": zones}


def post_zone_set(client, device_token, zones: list[dict], active_from: str, frame: dict = DEFAULT_FRAME):
    """A zone set travels inside a buckets request; here without buckets."""
    zone_set_body = build_envelope(zone_sets=[reported_zone_set(zones, active_from, frame)])
    return post_device_json(client, "buckets", zone_set_body, device_token)


def count_bucket(zone_name: str, zone_set_hash: str, start: str, counts=None, observed_s: int = 300) -> dict:
    return {
        "zone_name": zone_name,
        "zone_set_hash": zone_set_hash,
        "start": start,
        "duration_s": 300,
        "observed_s": observed_s,
        "counts": {"in": {"car": 3}} if counts is None else counts,
    }


def post_buckets(client, device_token, buckets: list[dict], zone_sets: list[dict] | None = None):
    return post_device_json(client, "buckets", build_envelope(buckets=buckets, zone_sets=zone_sets or []), device_token)
