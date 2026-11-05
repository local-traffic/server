import pytest
from django.contrib.auth.models import User
from django.test import Client

from devices.models import Device, RevokedDeviceKey
from tests.device_signing import post_snapshot
from tests.report_bodies import count_bucket, hash_zone_set, line_zone, post_buckets, post_zone_set

ZONES = [line_zone("Main")]


@pytest.fixture(autouse=True)
def snapshot_media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def operator_client(db) -> Client:
    operator = User.objects.create_superuser(username="operator", password=None)
    signed_in_client = Client()
    signed_in_client.force_login(operator)
    return signed_in_client


@pytest.fixture
def reporting_device(client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, ZONES, "2026-11-05T14:00:00Z")
    bucket = count_bucket("Main", hash_zone_set(ZONES, {"width": 1280, "height": 720}), "2026-11-05T14:05:00Z")
    post_buckets(client, paired_device, device_key, [bucket])
    post_snapshot(client, paired_device.id, device_key, "2026-11-05T14:06:00Z")
    return paired_device


def run_device_action(operator_client, action_name: str, device: Device):
    return operator_client.post(
        "/admin/devices/device/", {"action": action_name, "_selected_action": [device.id]}, follow=True
    )


@pytest.mark.spec("ADMIN-1")
def test_admin_is_closed_to_non_staff(owner_client):
    assert owner_client.get("/admin/devices/device/").status_code == 302


@pytest.mark.spec("ADMIN-2")
@pytest.mark.parametrize(
    ("action_name", "expected_badge"),
    [("mark_verified", "verified"), ("mark_flagged", "flagged"), ("reset_to_new", "new")],
)
def test_operator_sets_the_badge(operator_client, paired_device, action_name, expected_badge):
    paired_device.badge = Device.Badge.FLAGGED if expected_badge != "flagged" else Device.Badge.NEW
    paired_device.save()

    run_device_action(operator_client, action_name, paired_device)

    paired_device.refresh_from_db()
    assert paired_device.badge == expected_badge


@pytest.mark.spec("ADMIN-2")
def test_operator_blocks_and_unblocks_a_device(operator_client, paired_device):
    run_device_action(operator_client, "block_devices", paired_device)
    paired_device.refresh_from_db()
    assert paired_device.status == Device.Status.BLOCKED

    run_device_action(operator_client, "unblock_devices", paired_device)

    paired_device.refresh_from_db()
    assert paired_device.status == Device.Status.ACTIVE
    assert not RevokedDeviceKey.objects.exists()


@pytest.mark.spec("ADMIN-3")
def test_device_page_shows_the_snapshot_with_zones_and_counting_points(operator_client, reporting_device):
    device_page = operator_client.get(f"/admin/devices/device/{reporting_device.id}/change/")

    page_html = device_page.content.decode()
    assert device_page.status_code == 200
    assert f"/api/v1/me/devices/{reporting_device.id}/snapshot" in page_html
    assert "<svg" in page_html and "Main" in page_html


@pytest.mark.spec("ADMIN-4")
@pytest.mark.parametrize("model_path", ["measurements/countbucket", "reporting/reportrequest"])
def test_append_only_rows_are_read_only_in_admin(operator_client, reporting_device, model_path):
    assert operator_client.get(f"/admin/{model_path}/").status_code == 200
    assert operator_client.get(f"/admin/{model_path}/add/").status_code == 403


@pytest.mark.spec("ADMIN-5")
def test_conflicting_buckets_are_listed(operator_client, client, reporting_device, device_key):
    changed_bucket = count_bucket(
        "Main", hash_zone_set(ZONES, {"width": 1280, "height": 720}), "2026-11-05T14:05:00Z", {"in": {"car": 50}}
    )
    post_buckets(client, reporting_device, device_key, [changed_bucket])

    conflict_page = operator_client.get("/admin/measurements/countbucketconflict/")

    assert conflict_page.status_code == 200
    assert "Main" in conflict_page.content.decode()


@pytest.mark.spec("ADMIN-3")
def test_zone_names_from_devices_are_escaped_in_the_admin(operator_client, client, paired_device, device_key):
    post_zone_set(client, paired_device, device_key, [line_zone("<script>alert(1)</script>")], "2026-11-05T14:00:00Z")
    post_snapshot(client, paired_device.id, device_key, "2026-11-05T14:06:00Z")

    page_html = operator_client.get(f"/admin/devices/device/{paired_device.id}/change/").content.decode()

    assert "<script>alert(1)</script>" not in page_html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page_html
