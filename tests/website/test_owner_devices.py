from datetime import timedelta

import pytest
import time_machine
from django.contrib.auth.models import User
from django.utils import timezone

from devices.models import Device, PairingCode
from devices.pairing_codes import PAIRING_CODE_LIFETIME, hash_pairing_code
from local_views.models import LocalView
from reporting.utc_time import format_utc_timestamp
from tests.device_signing import SimulatedDeviceKey, post_snapshot
from tests.report_bodies import line_zone, post_zone_set
from tests.reporting.test_pairing import post_pair


@pytest.fixture(autouse=True)
def snapshot_media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def assert_api_error(api_response, http_status: int, error_code: str):
    assert api_response.status_code == http_status
    assert api_response.json()["error"] == error_code


@pytest.mark.spec("WEB-AUTH-2")
def test_owner_endpoints_need_a_signed_in_user(client, paired_device):
    assert_api_error(client.get("/api/v1/me/devices"), 401, "not_signed_in")


@pytest.mark.spec("WEB-ME-1")
def test_me_shows_the_display_name(owner_client):
    me_response = owner_client.get("/api/v1/me")

    assert me_response.json()["display_name"] == "Jana N."


@pytest.mark.spec("WEB-DEV-1")
def test_owner_lists_own_devices_only(owner_client, paired_device, device_owner):
    Device.objects.create_paired(owner=User.objects.create_user(username="x"), name="Foreign", public_key=b"k" * 32)

    device_list = owner_client.get("/api/v1/me/devices").json()["devices"]

    assert [listed_device["id"] for listed_device in device_list] == [paired_device.id]
    assert device_list[0] | {"last_report_at": None} == {
        "id": paired_device.id,
        "name": "Kodaňská window",
        "status": "active",
        "badge": "new",
        "is_public": False,
        "last_report_at": None,
        "software_version": "",
    }


@pytest.mark.spec("WEB-DEV-2")
@pytest.mark.spec("REQ-DEV-2")
def test_owner_renames_and_publishes_a_device(owner_client, paired_device):
    patch_response = owner_client.patch(
        f"/api/v1/me/devices/{paired_device.id}",
        data={"name": "Window", "is_public": True},
        content_type="application/json",
    )

    assert patch_response.status_code == 200
    paired_device.refresh_from_db()
    assert (paired_device.name, paired_device.is_public) == ("Window", True)


@pytest.mark.spec("WEB-DEV-2")
def test_empty_device_name_is_invalid(owner_client, paired_device):
    patch_response = owner_client.patch(
        f"/api/v1/me/devices/{paired_device.id}", data={"name": ""}, content_type="application/json"
    )

    assert_api_error(patch_response, 422, "invalid_field")


@pytest.mark.spec("WEB-DEV-3")
@pytest.mark.spec("REQ-DEV-3")
def test_owner_deletes_a_device_with_its_data(owner_client, paired_device):
    delete_response = owner_client.delete(f"/api/v1/me/devices/{paired_device.id}")

    assert delete_response.status_code == 204
    assert not Device.objects.exists()


@pytest.mark.spec("WEB-AUTH-2")
@pytest.mark.parametrize("request_method", ["patch", "delete"])
def test_another_users_device_looks_missing(stranger_client, paired_device, request_method):
    api_response = getattr(stranger_client, request_method)(
        f"/api/v1/me/devices/{paired_device.id}", data={"is_public": True}, content_type="application/json"
    )

    assert_api_error(api_response, 404, "not_found")
    assert Device.objects.get().is_public is False


@pytest.mark.spec("WEB-AUTH-2")
def test_staff_can_change_any_device(staff_client, paired_device):
    patch_response = staff_client.patch(
        f"/api/v1/me/devices/{paired_device.id}", data={"is_public": True}, content_type="application/json"
    )

    assert patch_response.status_code == 200


@pytest.mark.spec("WEB-PAIR-1")
@pytest.mark.spec("REQ-DEV-1")
def test_owner_creates_a_pairing_link(owner_client, device_owner, settings):
    settings.PUBLIC_BASE_URL = "https://localtraffic.example"

    code_response = owner_client.post(
        "/api/v1/me/pairing_codes", data={"device_name": "Window"}, content_type="application/json"
    )

    assert code_response.status_code == 201
    pairing_answer = code_response.json()
    assert pairing_answer["link"] == f"https://localtraffic.example/pair/{pairing_answer['code']}"
    stored_code = PairingCode.objects.get(code_hash=hash_pairing_code(pairing_answer["code"]))
    assert (stored_code.owner, stored_code.device_name) == (device_owner, "Window")


@pytest.mark.spec("WEB-PAIR-1")
def test_pairing_code_for_replacing_the_key_of_a_foreign_device_is_refused(stranger_client, paired_device):
    code_response = stranger_client.post(
        "/api/v1/me/pairing_codes", data={"target_device": paired_device.id}, content_type="application/json"
    )

    assert_api_error(code_response, 404, "not_found")
    assert not PairingCode.objects.exists()


@pytest.mark.spec("RPT-SNP-4")
def test_owner_sees_the_latest_snapshot(owner_client, client, paired_device, device_key):
    post_snapshot(client, paired_device.id, device_key, "2026-11-05T14:30:00Z")

    snapshot_response = owner_client.get(f"/api/v1/me/devices/{paired_device.id}/snapshot")

    assert snapshot_response.status_code == 200
    assert snapshot_response["Content-Type"] == "image/jpeg"
    assert snapshot_response["Cache-Control"] == "private, no-store"


@pytest.mark.spec("RPT-SNP-4")
def test_snapshot_is_hidden_from_other_users_and_visitors(stranger_client, client, paired_device, device_key):
    post_snapshot(client, paired_device.id, device_key, "2026-11-05T14:30:00Z")
    paired_device.is_public = True
    paired_device.save()

    assert_api_error(stranger_client.get(f"/api/v1/me/devices/{paired_device.id}/snapshot"), 404, "not_found")
    assert client.get(f"/media/snapshots/{paired_device.id}.jpg").status_code == 404


@pytest.mark.spec("RPT-SNP-4")
def test_staff_sees_any_snapshot(staff_client, client, paired_device, device_key):
    post_snapshot(client, paired_device.id, device_key, "2026-11-05T14:30:00Z")

    assert staff_client.get(f"/api/v1/me/devices/{paired_device.id}/snapshot").status_code == 200


@pytest.mark.spec("WEB-DEV-4")
def test_owner_sees_the_current_zone_set(owner_client, client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], "2026-11-05T14:00:00Z")

    zone_set_answer = owner_client.get(f"/api/v1/me/devices/{paired_device.id}/zones").json()

    assert zone_set_answer["active_from"] == "2026-11-05T14:00:00.000Z"
    assert zone_set_answer["zones"][0]["name"] == "Main"


@pytest.mark.spec("WEB-ME-2")
@pytest.mark.spec("REQ-ACC-2")
def test_deleting_the_account_signs_out_and_deletes_everything(owner_client, paired_device, device_owner):
    delete_response = owner_client.delete("/api/v1/me")

    assert delete_response.status_code == 204
    assert not User.objects.filter(pk=device_owner.pk).exists()
    assert not Device.objects.exists()
    assert_api_error(owner_client.get("/api/v1/me"), 401, "not_signed_in")


@pytest.mark.spec("REQ-ACC-1")
def test_password_sign_in_is_not_offered(client, device_owner):
    device_owner.set_password("a-strong-password")
    device_owner.save()

    login_response = client.post(
        "/_allauth/browser/v1/auth/login",
        data={"username": "jana", "password": "a-strong-password"},
        content_type="application/json",
    )

    assert login_response.status_code in (400, 403, 404)
    assert "_auth_user_id" not in client.session


@pytest.mark.spec("WEB-AUTH-3")
def test_changes_without_a_csrf_token_are_refused(device_owner, paired_device):
    from django.test import Client

    csrf_checking_client = Client(enforce_csrf_checks=True)
    csrf_checking_client.force_login(device_owner)

    patch_response = csrf_checking_client.patch(
        f"/api/v1/me/devices/{paired_device.id}", data={"is_public": True}, content_type="application/json"
    )

    assert patch_response.status_code == 403
    paired_device.refresh_from_db()
    assert not paired_device.is_public


@pytest.mark.spec("WEB-ME-3")
def test_me_shows_account_facts(owner_client, device_owner, paired_device):
    device_owner.socialaccount_set.create(provider="github", uid="17", extra_data={"email": "jana@example.org"})
    device_owner.socialaccount_set.create(provider="google", uid="42", extra_data={})
    LocalView.objects.create(slug="kodanska", title="Kodaňská", owner=device_owner, area={})

    me_answer = owner_client.get("/api/v1/me").json()

    assert me_answer["created_at"] == format_utc_timestamp(device_owner.date_joined)
    assert me_answer["sign_in_accounts"] == [
        {"provider": "github", "email": "jana@example.org"},
        {"provider": "google", "email": None},
    ]
    assert (me_answer["device_count"], me_answer["local_view_count"]) == (1, 1)


def create_pairing_link(signed_in_client, **code_request) -> str:
    return signed_in_client.post("/api/v1/me/pairing_codes", data=code_request, content_type="application/json").json()[
        "code"
    ]


@pytest.mark.spec("WEB-PAIR-2")
def test_new_pairing_code_is_waiting(owner_client):
    pairing_code = create_pairing_link(owner_client)

    code_status = owner_client.get(f"/api/v1/me/pairing_codes/{pairing_code.lower()}").json()

    assert code_status == {"status": "waiting", "device_id": None}


@pytest.mark.spec("WEB-PAIR-2")
def test_used_pairing_code_names_the_new_device(owner_client, client):
    pairing_code = create_pairing_link(owner_client)
    paired_device_id = post_pair(client, pairing_code, SimulatedDeviceKey()).json()["device_id"]

    code_status = owner_client.get(f"/api/v1/me/pairing_codes/{pairing_code}").json()

    assert code_status == {"status": "paired", "device_id": paired_device_id}


@pytest.mark.spec("WEB-PAIR-2")
def test_used_replace_key_code_names_the_rekeyed_device(owner_client, client, paired_device):
    pairing_code = create_pairing_link(owner_client, target_device=paired_device.id)
    post_pair(client, pairing_code, SimulatedDeviceKey())

    code_status = owner_client.get(f"/api/v1/me/pairing_codes/{pairing_code}").json()

    assert code_status == {"status": "paired", "device_id": paired_device.id}


@pytest.mark.spec("WEB-PAIR-2")
def test_unused_pairing_code_expires(owner_client):
    pairing_code = create_pairing_link(owner_client)

    with time_machine.travel(timezone.now() + PAIRING_CODE_LIFETIME + timedelta(seconds=1)):
        code_status = owner_client.get(f"/api/v1/me/pairing_codes/{pairing_code}").json()

    assert code_status == {"status": "expired", "device_id": None}


@pytest.mark.spec("WEB-PAIR-2")
def test_unknown_or_foreign_pairing_code_looks_missing(owner_client, stranger_client):
    pairing_code = create_pairing_link(owner_client)

    assert_api_error(stranger_client.get(f"/api/v1/me/pairing_codes/{pairing_code}"), 404, "not_found")
    assert_api_error(owner_client.get("/api/v1/me/pairing_codes/AAAA-BBBB"), 404, "not_found")
