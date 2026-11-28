import logging
from collections.abc import Callable
from datetime import datetime
from functools import partial, wraps
from typing import Protocol

from django.conf import settings
from django.db import transaction
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from devices.models import Device
from reporting.device_authentication import authenticate_device
from reporting.envelope import ClockStatus, ReportEnvelope, SoftwareVersion, parse_json_object, validate_report_body
from reporting.models import ReportRequest
from reporting.rejections import ReportRejection
from reporting.utc_time import format_utc_timestamp

MAX_JSON_BODY_BYTES = 1024 * 1024

rejected_token_log = logging.getLogger("reporting.rejected_tokens")


class LoggedReportFields(Protocol):
    """What the request log reads from a parsed report: JSON envelopes and snapshot headers both provide it."""

    format: str
    software: SoftwareVersion
    clock: ClockStatus | None
    sent_at: datetime | None


ReportProcessor = Callable[[Device, object, ReportRequest], dict]
ReportParser = Callable[[], tuple[object, LoggedReportFields]]


def read_post_body(request: HttpRequest, max_body_bytes: int) -> bytes:
    if request.method != "POST":
        raise ReportRejection(405, "method_not_allowed", "report endpoints accept only POST")
    if int(request.META.get("CONTENT_LENGTH") or 0) > max_body_bytes:
        raise ReportRejection(413, "too_large", f"body is larger than {max_body_bytes} bytes")
    return request.body


def client_address(request: HttpRequest) -> str:
    return request.META.get("REMOTE_ADDR", "")


def log_rejected_token(request: HttpRequest, rejection: ReportRejection) -> None:
    if rejection.http_status == 401:
        rejected_token_log.warning(
            "rejected report: %s address=%s path=%s", rejection.error_code, client_address(request), request.path
        )


def clock_offset_ms(received_at: datetime, envelope: LoggedReportFields | None) -> int | None:
    if envelope is None or envelope.sent_at is None:
        return None
    return round((received_at - envelope.sent_at).total_seconds() * 1000)


def store_report_request(
    device: Device,
    endpoint_name: str,
    logged_body: bytes,
    received_at: datetime,
    envelope: LoggedReportFields | None,
    response_status: int,
) -> ReportRequest:
    return ReportRequest.objects.create(
        device=device,
        endpoint=endpoint_name,
        received_at=received_at,
        raw_body=logged_body,
        clock_offset_ms=clock_offset_ms(received_at, envelope),
        is_ntp_synced=envelope.clock.is_ntp_synced if envelope and envelope.clock else None,
        report_format=envelope.format if envelope else "",
        software_version=envelope.software.version if envelope else "",
        response_status=response_status,
    )


def record_accepted_report(device: Device, envelope: LoggedReportFields, received_at: datetime) -> None:
    device.last_report_at = received_at
    device.software_version = envelope.software.version
    device.save(update_fields=["last_report_at", "software_version"])


def is_format_deprecated(report_format: str) -> bool:
    return report_format.split(".")[0] in settings.DEPRECATED_REPORT_FORMATS


def build_report_answer(device: Device, received_at: datetime, report_format: str, endpoint_answer: dict) -> dict:
    return {
        "server_time": format_utc_timestamp(received_at),
        "device_status": device.status,
        "notice": "format_deprecated" if is_format_deprecated(report_format) else None,
    } | endpoint_answer


def answer_accepted_report(answer_body: dict) -> JsonResponse:
    accepted_response = JsonResponse(answer_body)
    if answer_body["notice"] == "format_deprecated":
        accepted_response["Deprecation"] = "true"
    return accepted_response


def lock_device_reports(device: Device) -> None:
    """Serializes concurrent reports of one device, so ordering checks see each other's writes."""
    Device.objects.select_for_update().get(pk=device.pk)


def parse_report_envelope(body_bytes: bytes) -> tuple[dict, ReportEnvelope]:
    report_body = parse_json_object(body_bytes)
    return report_body, validate_report_body(ReportEnvelope, report_body)


def process_device_report(
    device: Device,
    endpoint_name: str,
    logged_body: bytes,
    parse_report: ReportParser,
    process_report: ReportProcessor,
) -> JsonResponse:
    received_at = timezone.now()
    envelope = None
    try:
        report_body, envelope = parse_report()
        with transaction.atomic():
            lock_device_reports(device)
            report_request = store_report_request(device, endpoint_name, logged_body, received_at, envelope, 200)
            endpoint_answer = process_report(device, report_body, report_request)
            record_accepted_report(device, envelope, received_at)
    except ReportRejection as rejection:
        store_report_request(device, endpoint_name, logged_body, received_at, envelope, rejection.http_status)
        return rejection.as_response()
    return answer_accepted_report(build_report_answer(device, received_at, envelope.format, endpoint_answer))


def device_json_endpoint(endpoint_name: str):
    def wrap_report_processor(process_report: ReportProcessor):
        @csrf_exempt
        @wraps(process_report)
        def device_report_view(request: HttpRequest) -> JsonResponse:
            try:
                body_bytes = read_post_body(request, MAX_JSON_BODY_BYTES)
                device = authenticate_device(request.headers)
            except ReportRejection as rejection:
                log_rejected_token(request, rejection)
                return rejection.as_response()
            return process_device_report(
                device, endpoint_name, body_bytes, partial(parse_report_envelope, body_bytes), process_report
            )

        return device_report_view

    return wrap_report_processor
