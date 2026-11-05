import json

import pytest
import time_machine

from devices.models import Device, RevokedDeviceKey
from reporting.models import ReportRequest
from tests.device_signing import SimulatedDeviceKey, build_envelope, post_signed_body, post_signed_json

RECEIVE_TIME = "2026-11-05T14:35:09.412Z"


def post_unpair(client, device: Device, device_key: SimulatedDeviceKey, **extra_fields):
    return post_signed_json(client, "unpair", build_envelope(device.id, **extra_fields), device_key, device.id)


def assert_error(report_response, http_status: int, error_code: str):
    assert report_response.status_code == http_status
    assert report_response.json()["error"] == error_code
    assert report_response.json()["message"]


@pytest.mark.spec("RPT-SIG-1")
@pytest.mark.spec("PAIR-UNP-1")
def test_signed_unpair_revokes_the_key_and_keeps_the_device(client, paired_device, device_key):
    unpair_response = post_unpair(client, paired_device, device_key)

    assert unpair_response.status_code == 200
    assert unpair_response.json()["device_status"] == "unpaired_by_device"
    paired_device.refresh_from_db()
    assert paired_device.status == Device.Status.UNPAIRED_BY_DEVICE
    assert RevokedDeviceKey.objects.filter(device_id=paired_device.id, reason="unpaired").exists()


@pytest.mark.spec("RPT-SIG-1")
def test_signature_over_other_bytes_than_sent_is_rejected(client, paired_device, device_key):
    signed_body = json.dumps(build_envelope(paired_device.id)).encode()
    sent_body = signed_body.replace(b'"0.1.0"', b'"0.1.1"')

    unpair_response = client.post(
        "/api/report/v1/unpair",
        data=sent_body,
        content_type="application/json",
        headers={"X-Device-Id": paired_device.id, "X-Signature": device_key.sign_base64(signed_body)},
    )

    assert_error(unpair_response, 401, "bad_signature")


@pytest.mark.spec("RPT-SIG-2")
def test_signature_of_another_key_is_rejected(client, paired_device):
    assert_error(post_unpair(client, paired_device, SimulatedDeviceKey()), 401, "bad_signature")


@pytest.mark.spec("RPT-SIG-2")
@pytest.mark.parametrize("missing_header", ["X-Signature", "X-Device-Id"])
def test_missing_signing_header_is_rejected(client, paired_device, device_key, missing_header):
    body_bytes = json.dumps(build_envelope(paired_device.id)).encode()
    signing_headers = {"X-Device-Id": paired_device.id, "X-Signature": device_key.sign_base64(body_bytes)}
    del signing_headers[missing_header]

    unpair_response = client.post(
        "/api/report/v1/unpair", data=body_bytes, content_type="application/json", headers=signing_headers
    )

    assert_error(unpair_response, 401, "bad_signature")


@pytest.mark.spec("RPT-SIG-2")
def test_signature_that_is_not_base64_is_rejected(client, paired_device):
    unpair_response = client.post(
        "/api/report/v1/unpair",
        data=json.dumps(build_envelope(paired_device.id)),
        content_type="application/json",
        headers={"X-Device-Id": paired_device.id, "X-Signature": "not base64!"},
    )

    assert_error(unpair_response, 401, "bad_signature")


@pytest.mark.spec("RPT-SIG-3")
def test_unknown_device_is_rejected(client, db, device_key):
    unknown_device_body = build_envelope("dev_0000000000000000")

    unpair_response = post_signed_json(client, "unpair", unknown_device_body, device_key, "dev_0000000000000000")

    assert_error(unpair_response, 401, "unknown_device")


@pytest.mark.spec("RPT-SIG-3")
@pytest.mark.spec("PAIR-UNP-1")
def test_revoked_device_signing_with_its_old_key_learns_it_is_revoked(client, paired_device, device_key):
    post_unpair(client, paired_device, device_key)

    assert_error(post_unpair(client, paired_device, device_key), 403, "device_revoked")


@pytest.mark.spec("RPT-SIG-3")
def test_revoked_status_is_not_told_to_another_key(client, paired_device, device_key):
    post_unpair(client, paired_device, device_key)

    assert_error(post_unpair(client, paired_device, SimulatedDeviceKey()), 401, "bad_signature")


@pytest.mark.spec("RPT-SIG-3")
def test_blocked_device_is_revoked(client, paired_device, device_key):
    paired_device.block()

    assert_error(post_unpair(client, paired_device, device_key), 403, "device_revoked")


@pytest.mark.spec("RPT-SIG-3")
def test_deleted_device_is_told_it_is_revoked(client, paired_device, device_key):
    deleted_device = Device(id=paired_device.id)
    paired_device.delete_with_all_data()

    assert_error(post_unpair(client, deleted_device, device_key), 403, "device_revoked")


@pytest.mark.spec("RPT-SIG-4")
def test_body_device_id_must_match_the_header(client, paired_device, device_key):
    mismatching_body = build_envelope("dev_ffffffffffffffff")

    unpair_response = post_signed_json(client, "unpair", mismatching_body, device_key, paired_device.id)

    assert_error(unpair_response, 400, "invalid_field")


@pytest.mark.spec("RPT-ENC-1")
def test_body_over_one_mebibyte_is_too_large(client, paired_device, device_key):
    oversized_body = build_envelope(paired_device.id, padding="x" * (1024 * 1024))

    assert_error(post_unpair(client, paired_device, device_key, padding=oversized_body["padding"]), 413, "too_large")


@pytest.mark.spec("RPT-ENC-2")
@pytest.mark.parametrize("sent_at", ["2026-11-05T15:35:07+01:00", "2026-11-05 14:35:07", "2026-11-05", "yesterday"])
def test_time_not_in_utc_with_z_is_invalid(client, paired_device, device_key, sent_at):
    assert_error(post_unpair(client, paired_device, device_key, sent_at=sent_at), 400, "invalid_field")


@pytest.mark.spec("RPT-ENC-3")
def test_unknown_fields_are_ignored_and_kept_in_the_raw_request(client, paired_device, device_key):
    unpair_response = post_unpair(client, paired_device, device_key, future_field={"x": 1})

    assert unpair_response.status_code == 200
    assert b"future_field" in bytes(ReportRequest.objects.get().raw_body)


@pytest.mark.spec("RPT-ENV-1")
@pytest.mark.parametrize("report_format", ["report/2.0", "report/1", "telemetry/1.0", ""])
def test_format_other_than_major_one_is_invalid(client, paired_device, device_key, report_format):
    assert_error(post_unpair(client, paired_device, device_key, format=report_format), 400, "invalid_field")


@pytest.mark.spec("RPT-ENV-1")
def test_any_minor_format_version_is_accepted(client, paired_device, device_key):
    assert post_unpair(client, paired_device, device_key, format="report/1.7").status_code == 200


@pytest.mark.spec("RPT-ENV-2")
def test_clock_offset_and_software_are_recorded(client, paired_device, device_key):
    with time_machine.travel(RECEIVE_TIME, tick=False):
        post_unpair(client, paired_device, device_key, software={"version": "0.2.0"})

    report_request = ReportRequest.objects.get()
    assert report_request.clock_offset_ms == 2000
    assert report_request.is_ntp_synced is True
    assert report_request.software_version == "0.2.0"
    paired_device.refresh_from_db()
    assert paired_device.software_version == "0.2.0"
    assert paired_device.last_report_at.isoformat() == "2026-11-05T14:35:09.412000+00:00"


@pytest.mark.spec("RPT-ENV-3")
@pytest.mark.parametrize("required_field", ["format", "device_id", "sent_at", "software"])
def test_missing_envelope_field_is_invalid(client, paired_device, device_key, required_field):
    incomplete_body = build_envelope(paired_device.id)
    del incomplete_body[required_field]

    unpair_response = post_signed_json(client, "unpair", incomplete_body, device_key, paired_device.id)

    assert_error(unpair_response, 400, "invalid_field")


@pytest.mark.spec("RPT-ENV-3")
def test_clock_is_optional(client, paired_device, device_key):
    body_without_clock = build_envelope(paired_device.id)
    del body_without_clock["clock"]

    assert post_signed_json(client, "unpair", body_without_clock, device_key, paired_device.id).status_code == 200


@pytest.mark.spec("RPT-ERR-2")
@pytest.mark.parametrize("unparsable_body", [b"{not json", b"[1, 2]", b'"text"', b"\xff\xfe"])
def test_body_that_is_not_a_json_object_is_bad_json(client, paired_device, device_key, unparsable_body):
    unpair_response = post_signed_body(client, "unpair", unparsable_body, device_key, paired_device.id)

    assert_error(unpair_response, 400, "bad_json")


@pytest.mark.spec("RPT-ERR-1")
def test_report_endpoints_accept_only_post(client, paired_device):
    get_response = client.get("/api/report/v1/unpair")

    assert_error(get_response, 405, "method_not_allowed")


@pytest.mark.spec("RPT-LOG-1")
def test_rejected_request_with_valid_signature_is_logged_with_its_status(client, paired_device, device_key):
    post_unpair(client, paired_device, device_key, format="report/9.0")

    report_request = ReportRequest.objects.get()
    assert report_request.response_status == 400
    assert report_request.endpoint == "unpair"


@pytest.mark.spec("RPT-LOG-2")
def test_request_with_bad_signature_is_not_logged(client, paired_device):
    post_unpair(client, paired_device, SimulatedDeviceKey())

    assert not ReportRequest.objects.exists()


@pytest.mark.spec("RPT-VER-1")
def test_deprecated_format_is_answered_with_a_notice(client, paired_device, device_key, settings):
    settings.DEPRECATED_REPORT_FORMATS = {"report/1"}

    unpair_response = post_unpair(client, paired_device, device_key)

    assert unpair_response.json()["notice"] == "format_deprecated"
    assert unpair_response["Deprecation"] == "true"


@pytest.mark.spec("RPT-VER-1")
def test_current_format_has_no_notice(client, paired_device, device_key):
    unpair_response = post_unpair(client, paired_device, device_key)

    assert unpair_response.json()["notice"] is None
    assert "Deprecation" not in unpair_response
