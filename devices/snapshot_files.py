import os
from pathlib import Path

from django.conf import settings


def scene_snapshot_path(device_id: str) -> Path:
    return Path(settings.MEDIA_ROOT) / "snapshots" / f"{device_id}.jpg"


def write_scene_snapshot(device_id: str, jpeg_bytes: bytes) -> Path:
    snapshot_path = scene_snapshot_path(device_id)
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    partial_path = snapshot_path.with_suffix(".partial")
    partial_path.write_bytes(jpeg_bytes)
    os.replace(partial_path, snapshot_path)
    return snapshot_path


def delete_scene_snapshot(device_id: str) -> None:
    scene_snapshot_path(device_id).unlink(missing_ok=True)
