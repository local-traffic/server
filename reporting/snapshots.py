import hashlib
from typing import NamedTuple

from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from pydantic import BaseModel, Field

from devices.models import Device
from devices.snapshot_files import write_scene_snapshot
from reporting.device_authentication import authenticate_device
from reporting.device_endpoints import log_rejected_token, process_device_report, read_post_body
from reporting.envelope import ReportFormat, SoftwareVersion, UtcTimestamp, validate_report_body
from reporting.models import ReportRequest, SceneSnapshot
from reporting.rejections import ReportRejection, invalid_field

MAX_SNAPSHOT_BYTES = 2 * 1024 * 1024
JPEG_START_MARKER = b"\xff\xd8\xff"
LOGGED_SNAPSHOT_HEADERS = ("X-Report-Format", "X-Captured-At", "X-Zone-Set-Hash")


class SnapshotHeaders(BaseModel):
    format: ReportFormat
    captured_at: UtcTimestamp
    zone_set_hash: str = Field(min_length=1, max_length=80)
    software: SoftwareVersion
    clock: None = None
    sent_at: None = None


class SnapshotUpload(NamedTuple):
    snapshot_headers: SnapshotHeaders
    jpeg_bytes: bytes


def describe_snapshot_request(request_headers, jpeg_bytes: bytes) -> bytes:
    """What the request log keeps of a snapshot: its headers and the image hash, not the image."""
    logged_header_values = [request_headers.get(header_name, "") for header_name in LOGGED_SNAPSHOT_HEADERS]
    return "\n".join([*logged_header_values, hashlib.sha256(jpeg_bytes).hexdigest()]).encode()


def parse_snapshot_upload(request_headers, jpeg_bytes: bytes) -> SnapshotUpload:
    snapshot_headers = validate_report_body(
        SnapshotHeaders,
        {
            "format": request_headers.get("X-Report-Format"),
            "captured_at": request_headers.get("X-Captured-At"),
            "zone_set_hash": request_headers.get("X-Zone-Set-Hash"),
            "software": {"version": request_headers.get("X-Software-Version")},
        },
    )
    if not jpeg_bytes.startswith(JPEG_START_MARKER):
        raise invalid_field("body must be a JPEG image")
    return SnapshotUpload(snapshot_headers, jpeg_bytes)


def store_scene_snapshot(device: Device, snapshot_upload: SnapshotUpload, report_request: ReportRequest) -> dict:
    snapshot_headers = snapshot_upload.snapshot_headers
    stored_snapshot = SceneSnapshot.objects.filter(device=device).first()
    if stored_snapshot and stored_snapshot.captured_at >= snapshot_headers.captured_at:
        return {"stored": False}
    write_scene_snapshot(device.id, snapshot_upload.jpeg_bytes)
    SceneSnapshot.objects.update_or_create(
        device=device,
        defaults={"captured_at": snapshot_headers.captured_at, "zone_set_hash": snapshot_headers.zone_set_hash},
    )
    return {"stored": True}


@csrf_exempt
def receive_snapshot(request: HttpRequest) -> JsonResponse:
    try:
        jpeg_bytes = read_post_body(request, MAX_SNAPSHOT_BYTES)
        device = authenticate_device(request.headers)
    except ReportRejection as rejection:
        log_rejected_token(request, rejection)
        return rejection.as_response()

    def parse_upload() -> tuple[SnapshotUpload, SnapshotHeaders]:
        snapshot_upload = parse_snapshot_upload(request.headers, jpeg_bytes)
        return snapshot_upload, snapshot_upload.snapshot_headers

    logged_body = describe_snapshot_request(request.headers, jpeg_bytes)
    return process_device_report(device, "snapshots", logged_body, parse_upload, store_scene_snapshot)
