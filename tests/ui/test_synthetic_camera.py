from datetime import UTC, datetime
from pathlib import Path

import pytest
from playwright.sync_api import expect

from devices.pairing_codes import create_pairing_code
from tests.synthetic_camera import ZONE_NAME, SyntheticCamera
from tests.ui.conftest import report_public_camera, sign_in_browser
from tests.ui.test_device_statistics import CAMERA_COUNTS, counting_point_card, open_statistics
from tests.ui.test_front_page import KODANSKA

pytestmark = pytest.mark.ui

SCREENSHOT_DIR = Path(__file__).parents[2] / "test_results" / "ui"
HISTORY_HOURS = 6


@pytest.fixture
def synthetic_camera(live_server, device_owner, transactional_db) -> SyntheticCamera:
    """Pairs and reports over real HTTP, exactly like an edge device would."""
    camera = SyntheticCamera(live_server.url)
    camera.pair(create_pairing_code(device_owner, device_name="Synthetic camera"))
    assert camera.report_history(HISTORY_HOURS, datetime.now(UTC)) == HISTORY_HOURS * 12
    return camera


@pytest.mark.spec("WEB-STAT-8")
@pytest.mark.spec("RPT-BKT-10")
def test_synthetic_camera_shows_speed_and_noise_histograms(website, client, device_owner, synthetic_camera):
    sign_in_browser(website, client, device_owner)
    open_statistics(website, synthetic_camera.device_id)
    website.get_by_role("button", name="6 hours").click()

    card = counting_point_card(website, ZONE_NAME)
    expect(card.get_by_test_id("speed-histogram").locator("canvas")).to_be_visible()
    expect(card.get_by_test_id("noise-histogram").locator("canvas")).to_be_visible()
    expect(card.get_by_test_id("speed-histogram")).to_contain_text("vehicles measured")
    website.wait_for_timeout(500)
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    website.screenshot(path=SCREENSHOT_DIR / "synthetic-camera-statistics.png", full_page=True)
    assert website.console_errors == []


@pytest.mark.spec("WEB-STAT-8")
def test_camera_without_measurements_shows_no_histograms(website, client, paired_device, device_key, transactional_db):
    report_public_camera(client, paired_device, device_key, "Kodaňská", KODANSKA, CAMERA_COUNTS)
    open_statistics(website, paired_device.id)

    card = counting_point_card(website, "Kodaňská")
    expect(card.locator("canvas")).to_have_count(1)
    expect(card.get_by_test_id("speed-histogram")).to_have_count(0)
    expect(card.get_by_test_id("noise-histogram")).to_have_count(0)
