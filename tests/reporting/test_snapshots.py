import pytest

from devices.snapshot_files import scene_snapshot_path
from reporting.models import ReportRequest, SceneSnapshot
from tests.device_signing import TINY_JPEG, SimulatedDeviceKey, post_snapshot

FIRST_CAPTURE = "2026-11-05T14:30:00Z"
LATER_CAPTURE = "2026-11-06T14:30:00Z"


@pytest.fixture(autouse=True)
def snapshot_media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.mark.spec("RPT-SNP-1")
def test_signed_snapshot_is_stored_as_the_device_file(client, paired_device, device_key):
    snapshot_response = post_snapshot(client, paired_device.id, device_key, FIRST_CAPTURE)

    assert snapshot_response.status_code == 200
    assert snapshot_response.json()["stored"] is True
    assert scene_snapshot_path(paired_device.id).read_bytes() == TINY_JPEG
    assert SceneSnapshot.objects.get(device=paired_device).captured_at.isoformat() == "2026-11-05T14:30:00+00:00"
    assert ReportRequest.objects.get().endpoint == "snapshots"


@pytest.mark.spec("RPT-SNP-1")
def test_snapshot_signed_by_another_key_is_rejected(client, paired_device):
    snapshot_response = post_snapshot(client, paired_device.id, SimulatedDeviceKey(), FIRST_CAPTURE)

    assert snapshot_response.status_code == 401
    assert not scene_snapshot_path(paired_device.id).exists()


@pytest.mark.spec("RPT-SNP-2")
def test_body_that_is_not_jpeg_is_invalid(client, paired_device, device_key):
    snapshot_response = post_snapshot(client, paired_device.id, device_key, FIRST_CAPTURE, jpeg_bytes=b"\x89PNG....")

    assert snapshot_response.status_code == 400
    assert snapshot_response.json()["error"] == "invalid_field"


@pytest.mark.spec("RPT-SNP-2")
def test_snapshot_over_two_mebibytes_is_too_large(client, paired_device, device_key):
    huge_jpeg = TINY_JPEG + b"\x00" * (2 * 1024 * 1024)

    snapshot_response = post_snapshot(client, paired_device.id, device_key, FIRST_CAPTURE, jpeg_bytes=huge_jpeg)

    assert snapshot_response.status_code == 413


@pytest.mark.spec("RPT-SNP-2")
def test_capture_time_not_in_utc_is_invalid(client, paired_device, device_key):
    snapshot_response = post_snapshot(client, paired_device.id, device_key, "2026-11-05T15:30:00+01:00")

    assert snapshot_response.status_code == 400


@pytest.mark.spec("RPT-SNP-3")
def test_newer_snapshot_replaces_the_stored_one(client, paired_device, device_key):
    post_snapshot(client, paired_device.id, device_key, FIRST_CAPTURE)
    newer_jpeg = TINY_JPEG + b"newer"

    post_snapshot(client, paired_device.id, device_key, LATER_CAPTURE, jpeg_bytes=newer_jpeg)

    assert scene_snapshot_path(paired_device.id).read_bytes() == newer_jpeg
    assert SceneSnapshot.objects.count() == 1


@pytest.mark.spec("RPT-SNP-3")
def test_replayed_older_snapshot_does_not_replace_a_newer_one(client, paired_device, device_key):
    post_snapshot(client, paired_device.id, device_key, LATER_CAPTURE)

    replay_response = post_snapshot(client, paired_device.id, device_key, FIRST_CAPTURE, jpeg_bytes=TINY_JPEG + b"old")

    assert replay_response.json()["stored"] is False
    assert scene_snapshot_path(paired_device.id).read_bytes() == TINY_JPEG
