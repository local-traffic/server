import pytest
import time_machine

from devices.models import Device, RevokedDeviceKey
from reporting.models import ReportRequest
from tests.device_tokens import SimulatedDeviceToken, build_envelope, post_device_body, post_device_json

RECEIVE_TIME = "2026-11-05T14:35:09.412Z"


def post_unpair(client, device_token: SimulatedDeviceToken, **extra_fields):
    return post_device_json(client, "unpair", build_envelope(**extra_fields), device_token)


def assert_error(report_response, http_status: int, error_code: str):
    assert report_response.status_code == http_status
    assert report_response.json()["error"] == error_code
    assert report_response.json()["message"]


@pytest.mark.spec("SR-61")
@pytest.mark.spec("SR-66")
def test_unpair_revokes_the_token_and_keeps_the_device(client, paired_device, device_token):
    unpair_response = post_unpair(client, device_token)

    assert unpair_response.status_code == 200
    assert unpair_response.json()["device_status"] == "unpaired_by_device"
    paired_device.refresh_from_db()
    assert paired_device.status == Device.Status.UNPAIRED_BY_DEVICE
    assert RevokedDeviceKey.objects.filter(device_id=paired_device.id, reason="unpaired").exists()


@pytest.mark.spec("SR-61")
def test_unknown_token_is_rejected(client, paired_device):
    assert_error(post_unpair(client, SimulatedDeviceToken()), 401, "bad_token")


@pytest.mark.spec("SR-61")
@pytest.mark.parametrize(
    "authorization_header",
    [None, "", "Bearer", "Bearer ", "Basic dXNlcjpwYXNz", "bearer {token}", "{token}"],
    ids=["missing", "empty", "scheme-only", "no-token", "basic", "lowercase-scheme", "no-scheme"],
)
def test_authorization_other_than_bearer_with_the_token_is_rejected(
    client, paired_device, device_token, authorization_header
):
    request_headers = {}
    if authorization_header is not None:
        request_headers["Authorization"] = authorization_header.format(token=device_token.device_token)

    unpair_response = client.post(
        "/api/report/v1/unpair", data=build_envelope(), content_type="application/json", headers=request_headers
    )

    assert_error(unpair_response, 401, "bad_token")


@pytest.mark.spec("SR-61")
@pytest.mark.spec("SR-66")
def test_revoked_device_sending_its_old_token_learns_it_is_revoked(client, paired_device, device_token):
    post_unpair(client, device_token)

    assert_error(post_unpair(client, device_token), 403, "device_revoked")


@pytest.mark.spec("SR-61")
def test_revoked_status_is_not_told_to_another_token(client, paired_device, device_token):
    post_unpair(client, device_token)

    assert_error(post_unpair(client, SimulatedDeviceToken()), 401, "bad_token")


@pytest.mark.spec("SR-61")
def test_blocked_device_is_revoked(client, paired_device, device_token):
    paired_device.block()

    assert_error(post_unpair(client, device_token), 403, "device_revoked")


@pytest.mark.spec("SR-61")
def test_deleted_device_is_told_it_is_revoked(client, paired_device, device_token):
    paired_device.delete_with_all_data()

    assert_error(post_unpair(client, device_token), 403, "device_revoked")


@pytest.mark.spec("SR-61")
def test_only_a_hash_of_the_token_is_stored(client, paired_device, device_token):
    paired_device.refresh_from_db()

    assert paired_device.token_hash == device_token.token_hash != device_token.device_token


@pytest.mark.spec("SR-61")
def test_body_over_one_mebibyte_is_too_large(client, paired_device, device_token):
    assert_error(post_unpair(client, device_token, padding="x" * (1024 * 1024)), 413, "too_large")


@pytest.mark.spec("SR-61")
@pytest.mark.parametrize("sent_at", ["2026-11-05T15:35:07+01:00", "2026-11-05 14:35:07", "2026-11-05", "yesterday"])
def test_time_not_in_utc_with_z_is_invalid(client, paired_device, device_token, sent_at):
    assert_error(post_unpair(client, device_token, sent_at=sent_at), 400, "invalid_field")


@pytest.mark.spec("SR-61")
def test_unknown_fields_are_ignored_and_kept_in_the_raw_request(client, paired_device, device_token):
    unpair_response = post_unpair(client, device_token, future_field={"x": 1})

    assert unpair_response.status_code == 200
    assert b"future_field" in bytes(ReportRequest.objects.get().raw_body)


@pytest.mark.spec("SR-61")
@pytest.mark.parametrize("report_format", ["report/2.0", "report/1", "telemetry/1.0", ""])
def test_format_other_than_major_one_is_invalid(client, paired_device, device_token, report_format):
    assert_error(post_unpair(client, device_token, format=report_format), 400, "invalid_field")


@pytest.mark.spec("SR-61")
def test_any_minor_format_version_is_accepted(client, paired_device, device_token):
    assert post_unpair(client, device_token, format="report/1.7").status_code == 200


@pytest.mark.spec("SR-61")
def test_clock_offset_and_software_are_recorded(client, paired_device, device_token):
    with time_machine.travel(RECEIVE_TIME, tick=False):
        post_unpair(client, device_token, software={"version": "0.2.0"})

    report_request = ReportRequest.objects.get()
    assert report_request.clock_offset_ms == 2000
    assert report_request.is_ntp_synced is True
    assert report_request.software_version == "0.2.0"
    paired_device.refresh_from_db()
    assert paired_device.software_version == "0.2.0"
    assert paired_device.last_report_at.isoformat() == "2026-11-05T14:35:09.412000+00:00"


@pytest.mark.spec("SR-61")
@pytest.mark.parametrize("required_field", ["format", "sent_at", "software"])
def test_missing_envelope_field_is_invalid(client, paired_device, device_token, required_field):
    incomplete_body = build_envelope()
    del incomplete_body[required_field]

    unpair_response = post_device_json(client, "unpair", incomplete_body, device_token)

    assert_error(unpair_response, 400, "invalid_field")


@pytest.mark.spec("SR-61")
def test_clock_is_optional(client, paired_device, device_token):
    body_without_clock = build_envelope()
    del body_without_clock["clock"]

    assert post_device_json(client, "unpair", body_without_clock, device_token).status_code == 200


@pytest.mark.spec("SR-65")
@pytest.mark.parametrize("unparsable_body", [b"{not json", b"[1, 2]", b'"text"', b"\xff\xfe"])
def test_body_that_is_not_a_json_object_is_bad_json(client, paired_device, device_token, unparsable_body):
    unpair_response = post_device_body(client, "unpair", unparsable_body, device_token)

    assert_error(unpair_response, 400, "bad_json")


@pytest.mark.spec("SR-65")
def test_report_endpoints_accept_only_post(client, paired_device):
    get_response = client.get("/api/report/v1/unpair")

    assert_error(get_response, 405, "method_not_allowed")


@pytest.mark.spec("SR-81")
def test_rejected_request_with_a_valid_token_is_logged_with_its_status(client, paired_device, device_token):
    post_unpair(client, device_token, format="report/9.0")

    report_request = ReportRequest.objects.get()
    assert report_request.response_status == 400
    assert report_request.endpoint == "unpair"


@pytest.mark.spec("SR-81")
def test_request_with_an_unknown_token_is_not_logged(client, paired_device):
    post_unpair(client, SimulatedDeviceToken())

    assert not ReportRequest.objects.exists()


@pytest.mark.spec("SR-67")
def test_deprecated_format_is_answered_with_a_notice(client, paired_device, device_token, settings):
    settings.DEPRECATED_REPORT_FORMATS = {"report/1"}

    unpair_response = post_unpair(client, device_token)

    assert unpair_response.json()["notice"] == "format_deprecated"
    assert unpair_response["Deprecation"] == "true"


@pytest.mark.spec("SR-67")
def test_current_format_has_no_notice(client, paired_device, device_token):
    unpair_response = post_unpair(client, device_token)

    assert unpair_response.json()["notice"] is None
    assert "Deprecation" not in unpair_response
