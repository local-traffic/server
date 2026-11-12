import re
from datetime import UTC, datetime, timedelta

import pytest
from playwright.sync_api import expect

from tests.report_bodies import count_bucket, hash_zone_set, line_zone, post_buckets, post_zone_set
from tests.ui.conftest import FRAME, format_utc, report_public_camera, sign_in_browser
from tests.ui.test_front_page import KODANSKA

pytestmark = pytest.mark.ui

CAMERA_COUNTS = {"in": {"car": 3, "bicycle": 1}, "out": {"car": 2}}


@pytest.fixture
def public_camera(client, paired_device, device_key, transactional_db):
    return report_public_camera(client, paired_device, device_key, "Kodaňská", KODANSKA, CAMERA_COUNTS)


@pytest.fixture
def private_unplaced_point(client, paired_device, device_key, transactional_db):
    zones = [line_zone("Back yard")]
    assert (
        post_zone_set(
            client, paired_device, device_key, zones, format_utc(datetime.now(UTC) - timedelta(hours=2))
        ).status_code
        == 200
    )
    latest_start = datetime.now(UTC).replace(second=0, microsecond=0) - timedelta(minutes=10)
    latest_start -= timedelta(minutes=latest_start.minute % 5)
    bucket = count_bucket("Back yard", hash_zone_set(zones, FRAME), format_utc(latest_start), {"in": {"car": 7}})
    assert post_buckets(client, paired_device, device_key, [bucket]).status_code == 200
    return paired_device


def open_statistics(website, device_id: str):
    website.goto(f"{website.base_url}/d/{device_id}")


def counting_point_card(website, point_name: str):
    return website.get_by_test_id("counting-point-card").filter(has=website.get_by_role("heading", name=point_name))


@pytest.mark.spec("WEB-STAT-1")
@pytest.mark.spec("WEB-STAT-3")
def test_visitor_sees_the_public_camera_with_totals_and_chart(website, public_camera, paired_device):
    open_statistics(website, paired_device.id)

    expect(website.get_by_role("heading", name="Kodaňská window")).to_be_visible()
    expect(website.get_by_test_id("device-badge")).to_have_text("new camera")
    card = counting_point_card(website, "Kodaňská")
    expect(card.get_by_test_id("total-in")).to_contain_text("48")
    expect(card.get_by_test_id("total-in")).to_contain_text("towards centre")
    expect(card.get_by_test_id("total-out")).to_contain_text("24")
    expect(card.get_by_test_id("class-totals")).to_contain_text("bicycle")
    expect(card.locator("canvas")).to_be_visible()
    assert website.console_errors == []


@pytest.mark.spec("WEB-STAT-1")
def test_unknown_device_is_not_found(website, transactional_db):
    open_statistics(website, "dev_unknown")

    expect(website.get_by_role("heading", name="Device not found")).to_be_visible()
    expect(website.get_by_role("link", name="map", exact=True)).to_have_attribute("href", "/")


@pytest.mark.spec("WEB-STAT-1")
def test_private_device_is_not_found_for_visitors(website, private_unplaced_point):
    open_statistics(website, private_unplaced_point.id)

    expect(website.get_by_role("heading", name="Device not found")).to_be_visible()


@pytest.mark.spec("WEB-STAT-1")
def test_owner_sees_private_unplaced_points(website, client, device_owner, private_unplaced_point):
    sign_in_browser(website, client, device_owner)
    open_statistics(website, private_unplaced_point.id)

    expect(counting_point_card(website, "Back yard").get_by_test_id("total-in")).to_contain_text("7")


@pytest.mark.spec("WEB-STAT-2")
def test_six_hours_asks_for_five_minute_steps(website, public_camera, paired_device):
    open_statistics(website, paired_device.id)
    expect(counting_point_card(website, "Kodaňská").locator("canvas")).to_be_visible()

    with website.expect_request(re.compile(r"/counts\?.*step=5m")):
        website.get_by_role("button", name="6 hours").click()


@pytest.mark.spec("WEB-STAT-4")
def test_zone_change_is_listed_under_the_chart(website, client, paired_device, device_key, public_camera):
    moved_zones = [line_zone("Kodaňská", geometry=((0.22, 0.52), (0.82, 0.52)))]
    moved_at = format_utc(datetime.now(UTC) - timedelta(minutes=30))
    assert post_zone_set(client, paired_device, device_key, moved_zones, moved_at).status_code == 200

    open_statistics(website, paired_device.id)

    expect(counting_point_card(website, "Kodaňská").get_by_test_id("zone-changes")).to_contain_text("zone moved at")


@pytest.mark.spec("WEB-STAT-5")
def test_counts_reload_every_minute(website, public_camera, paired_device):
    website.clock.install()
    open_statistics(website, paired_device.id)
    expect(counting_point_card(website, "Kodaňská").locator("canvas")).to_be_visible()

    with website.expect_request(re.compile(r"/counts\?")):
        website.clock.run_for(61_000)


@pytest.mark.spec("WEB-STAT-6")
def test_device_without_counting_points_says_so(website, paired_device, transactional_db):
    paired_device.is_public = True
    paired_device.save()

    open_statistics(website, paired_device.id)

    expect(website.get_by_test_id("no-counting-points")).to_contain_text("No counting points yet")


@pytest.mark.spec("WEB-STAT-7")
def test_owner_device_page_links_the_statistics(website, client, device_owner, private_unplaced_point):
    sign_in_browser(website, client, device_owner)
    website.goto(f"{website.base_url}/me/devices/{private_unplaced_point.id}")

    website.get_by_role("link", name="Statistics").click()

    expect(website).to_have_url(re.compile(rf"/d/{private_unplaced_point.id}$"))


@pytest.mark.spec("WEB-STAT-7")
def test_camera_panel_links_the_statistics(website, public_camera, paired_device):
    website.goto(f"{website.base_url}/?point={public_camera.id}")

    website.get_by_role("link", name="All counting points of this camera").click()

    expect(website).to_have_url(re.compile(rf"/d/{paired_device.id}$"))
