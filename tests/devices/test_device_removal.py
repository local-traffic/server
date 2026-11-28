import pytest
from django.contrib.auth.models import User

from accounts.account_deletion import delete_account_with_all_data
from devices.device_tokens import hash_device_token
from devices.models import CountingPoint, Device, PairingCode, RevokedDeviceKey, Zone
from devices.pairing_codes import create_pairing_code
from devices.snapshot_files import scene_snapshot_path
from measurements.models import CountBucket
from reporting.models import ReportRequest, ZoneSet
from tests.device_tokens import build_envelope, post_device_json, post_snapshot
from tests.report_bodies import count_bucket, hash_zone_set, line_zone, post_buckets, post_zone_set

ZONES = [line_zone("Main")]


@pytest.fixture(autouse=True)
def snapshot_media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def reporting_device(client, paired_device, device_token):
    post_zone_set(client, device_token, ZONES, "2026-11-05T14:00:00Z")
    bucket = count_bucket("Main", hash_zone_set(ZONES, {"width": 1280, "height": 720}), "2026-11-05T14:05:00Z")
    assert post_buckets(client, device_token, [bucket]).status_code == 200
    assert post_snapshot(client, device_token, "2026-11-05T14:06:00Z").status_code == 200
    return paired_device


def pair_with(client, pairing_code: str):
    return post_device_json(client, "pair", build_envelope(pairing_code=pairing_code), None)


def unpair(client, device_token):
    return post_device_json(client, "unpair", build_envelope(), device_token)


@pytest.mark.spec("SR-66")
@pytest.mark.spec("SR-90")
def test_deleting_a_device_deletes_all_its_data_and_leaves_a_tombstone(reporting_device):
    device_id, token_hash = reporting_device.id, reporting_device.token_hash

    reporting_device.delete_with_all_data()

    assert not Device.objects.exists()
    for device_model in (Zone, CountingPoint, CountBucket, ReportRequest, ZoneSet):
        assert not device_model.objects.exists(), device_model
    assert not scene_snapshot_path(device_id).exists()
    tombstone = RevokedDeviceKey.objects.get()
    assert (tombstone.device_id, tombstone.token_hash, tombstone.reason) == (device_id, token_hash, "deleted")


@pytest.mark.spec("SR-66")
def test_unpairing_from_the_device_keeps_all_its_data(client, reporting_device, device_token):
    unpair(client, device_token)

    assert CountBucket.objects.count() == 1
    assert scene_snapshot_path(reporting_device.id).exists()


@pytest.mark.spec("SR-66")
def test_blocking_revokes_the_key_and_keeps_the_data(reporting_device):
    reporting_device.block()

    assert reporting_device.status == Device.Status.BLOCKED
    assert RevokedDeviceKey.objects.get().reason == "blocked"
    assert CountBucket.objects.count() == 1


@pytest.mark.spec("SR-76")
def test_deleting_an_account_deletes_its_devices_codes_and_tombstones_the_keys(reporting_device, device_owner):
    create_pairing_code(device_owner)
    device_id = reporting_device.id

    delete_account_with_all_data(device_owner)

    assert not User.objects.filter(pk=device_owner.pk).exists()
    assert not Device.objects.exists()
    assert not PairingCode.objects.exists()
    assert RevokedDeviceKey.objects.get().device_id == device_id


@pytest.mark.spec("SR-66")
def test_replacing_the_key_keeps_the_device_history_and_needs_checks(client, reporting_device, device_owner):
    old_token_hash = reporting_device.token_hash
    reporting_device.badge = Device.Badge.VERIFIED
    reporting_device.save()

    pair_response = pair_with(client, create_pairing_code(device_owner, target_device=reporting_device))

    assert pair_response.status_code == 200
    assert pair_response.json()["device_id"] == reporting_device.id
    reporting_device.refresh_from_db()
    assert reporting_device.token_hash == hash_device_token(pair_response.json()["device_token"])
    assert reporting_device.badge == Device.Badge.VERIFIED
    assert RevokedDeviceKey.objects.get(token_hash=old_token_hash).reason == "replaced"
    assert CountBucket.objects.count() == 1
    assert all(CountingPoint.objects.values_list("needs_check", flat=True))


@pytest.mark.spec("SR-66")
def test_replaced_key_reactivates_a_device_unpaired_by_itself(client, reporting_device, device_owner, device_token):
    unpair(client, device_token)

    pair_with(client, create_pairing_code(device_owner, target_device=reporting_device))

    reporting_device.refresh_from_db()
    assert reporting_device.status == Device.Status.ACTIVE


@pytest.mark.spec("SR-66")
def test_blocked_device_cannot_replace_its_key(client, reporting_device, device_owner):
    reporting_device.block()

    pair_response = pair_with(client, create_pairing_code(device_owner, target_device=reporting_device))

    assert pair_response.status_code == 403
    assert pair_response.json()["error"] == "device_revoked"
    reporting_device.refresh_from_db()
    assert reporting_device.status == Device.Status.BLOCKED


@pytest.mark.spec("SR-81")
def test_stored_buckets_and_requests_cannot_be_updated(reporting_device):
    stored_bucket = CountBucket.objects.get()
    stored_bucket.counts = {"in": {"car": 1000}}

    with pytest.raises(ValueError, match="append-only"):
        stored_bucket.save()
    stored_request = ReportRequest.objects.first()
    with pytest.raises(ValueError, match="append-only"):
        stored_request.save()
