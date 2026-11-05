import hashlib
from typing import NamedTuple

from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from pydantic import BaseModel, Field

from devices.models import Device
from devices.snapshot_files import write_scene_snapshot
from reporting.device_authentication import authenticate_device
from reporting.envelope import ReportFormat, SoftwareVersion, UtcTimestamp, validate_report_body
from reporting.models import ReportRequest, SceneSnapshot
from reporting.rejections import ReportRejection, invalid_field
from reporting.signed_endpoints import SignedBody, log_rejected_signature, process_signed_report, read_post_body

MAX_SNAPSHOT_BYTES = 2 * 1024 * 1024
JPEG_START_MARKER = b"\xff\xd8\xff"
SIGNED_SNAPSHOT_HEADERS = ("X-Report-Format", "X-Captured-At", "X-Zone-Set-Hash")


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


def build_signed_snapshot_message(request_headers, jpeg_bytes: bytes) -> bytes:
    signed_header_values = [request_headers.get(header_name, "") for header_name in SIGNED_SNAPSHOT_HEADERS]
    return "\n".join([*signed_header_values, hashlib.sha256(jpeg_bytes).hexdigest()]).encode()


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
        signed_message = build_signed_snapshot_message(request.headers, jpeg_bytes)
        device = authenticate_device(request.headers, signed_message)
    except ReportRejection as rejection:
        log_rejected_signature(request, rejection)
        return rejection.as_response()

    def parse_upload(reporting_device: Device) -> tuple[SnapshotUpload, SnapshotHeaders]:
        snapshot_upload = parse_snapshot_upload(request.headers, jpeg_bytes)
        return snapshot_upload, snapshot_upload.snapshot_headers

    signed_body = SignedBody(signed_message, request.headers["X-Signature"])
    return process_signed_report(device, "snapshots", signed_body, parse_upload, store_scene_snapshot)
