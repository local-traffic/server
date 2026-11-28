from datetime import UTC, datetime
from pathlib import Path

import pytest
from playwright.sync_api import expect

from devices.models import Device
from devices.pairing_codes import create_pairing_code
from tests.synthetic_camera import ZONE_NAME, SyntheticCamera
from tests.ui.conftest import report_public_camera, sign_in_browser
from tests.ui.test_device_statistics import CAMERA_COUNTS, counting_point_card, open_statistics
from tests.ui.test_front_page import KODANSKA

pytestmark = pytest.mark.ui

SCREENSHOT_DIR = Path(__file__).parents[2] / "test_results" / "ui"
HISTORY_HOURS = 6
MAX_CONTENT_WIDTH_PX = 64 * 16


@pytest.fixture
def synthetic_camera(live_server, device_owner, transactional_db) -> SyntheticCamera:
    """Pairs and reports over real HTTP, exactly like an edge device would."""
    camera = SyntheticCamera(live_server.url)
    camera.pair(create_pairing_code(device_owner, device_name="Synthetic camera"))
    assert camera.report_history(HISTORY_HOURS, datetime.now(UTC)) == HISTORY_HOURS * 12
    return camera


@pytest.mark.spec("SR-134")
@pytest.mark.spec("SR-70")
@pytest.mark.spec("SR-71")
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


@pytest.mark.spec("SR-134")
def test_camera_without_measurements_shows_no_histograms(
    website, client, paired_device, device_token, transactional_db
):
    report_public_camera(client, paired_device, device_token, "Kodaňská", KODANSKA, CAMERA_COUNTS)
    open_statistics(website, paired_device.id)

    card = counting_point_card(website, "Kodaňská")
    expect(card.locator("canvas")).to_have_count(1)
    expect(card.get_by_test_id("speed-histogram")).to_have_count(0)
    expect(card.get_by_test_id("noise-histogram")).to_have_count(0)


@pytest.mark.spec("SR-134")
def test_camera_panel_under_the_map_shows_speed_and_noise(website, synthetic_camera):
    device = Device.objects.get(id=synthetic_camera.device_id)
    device.is_public = True
    device.save()
    counting_point = device.counting_points.get()
    counting_point.lat, counting_point.lon, counting_point.in_bearing_deg = KODANSKA["lat"], KODANSKA["lon"], 90
    counting_point.save()

    website.goto(f"{website.base_url}/?point={counting_point.id}")

    camera_panel = website.get_by_test_id("camera-panel")
    expect(camera_panel.get_by_test_id("speed-histogram").locator("canvas")).to_be_visible()
    expect(camera_panel.get_by_test_id("noise-histogram").locator("canvas")).to_be_visible()
    website.wait_for_timeout(500)
    counts_chart_box = camera_panel.get_by_test_id("counts-chart").bounding_box()
    speed_histogram_box = camera_panel.get_by_test_id("speed-histogram").bounding_box()
    noise_histogram_box = camera_panel.get_by_test_id("noise-histogram").bounding_box()
    assert abs(speed_histogram_box["x"] - counts_chart_box["x"]) <= 1
    histograms_right_edge = noise_histogram_box["x"] + noise_histogram_box["width"]
    assert abs(histograms_right_edge - (counts_chart_box["x"] + counts_chart_box["width"])) <= 1
    panel_header_box = camera_panel.locator(".camera-panel-header").bounding_box()
    assert panel_header_box["width"] <= MAX_CONTENT_WIDTH_PX
    website.screenshot(path=SCREENSHOT_DIR / "synthetic-camera-map-panel.png", full_page=True)
    assert website.console_errors == []
