import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from django.conf import settings
from django.core.cache import cache
from playwright.sync_api import sync_playwright

from devices.models import Zone
from tests.report_bodies import count_bucket, hash_zone_set, line_zone, post_buckets, post_zone_set

pytestmark = pytest.mark.ui

# Playwright's sync API runs an event loop in the test thread; Django would otherwise refuse ORM calls there
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

EMPTY_MAP_STYLE = {
    "version": 8,
    "sources": {},
    "layers": [{"id": "background", "type": "background", "paint": {"background-color": "#1b1f24"}}],
}
FRAME = {"width": 1280, "height": 720}


@pytest.fixture(scope="session")
def chromium_browser():
    if not (Path(settings.WEBSITE_DIST_DIR) / "index.html").exists():
        pytest.fail("frontend/dist missing, run: npm --prefix frontend run build")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE") or None)
        yield browser
        browser.close()


def answer_map_tiles_offline(route):
    if route.request.url.endswith("/styles/dark"):
        route.fulfill(status=200, content_type="application/json", body=json.dumps(EMPTY_MAP_STYLE))
    else:
        route.abort()


@pytest.fixture
def website(live_server, chromium_browser, settings):
    """A browser page on the live test server; map tiles answered offline; console errors collected."""
    cache.clear()
    settings.SESSION_COOKIE_SECURE = False
    settings.CSRF_COOKIE_SECURE = False
    browser_context = chromium_browser.new_context(viewport={"width": 1280, "height": 900})
    browser_context.route("https://tiles.openfreemap.org/**", answer_map_tiles_offline)
    page = browser_context.new_page()
    page.console_errors = []
    page.on("console", lambda message: message.type == "error" and page.console_errors.append(message.text))
    page.base_url = live_server.url
    yield page
    browser_context.close()


def five_minute_window_starts(window_count: int) -> list[datetime]:
    now = datetime.now(UTC)
    latest_start = now.replace(minute=now.minute - now.minute % 5, second=0, microsecond=0) - timedelta(minutes=5)
    return [latest_start - timedelta(minutes=5 * index) for index in range(window_count)]


def format_utc(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def report_public_camera(client, device, device_key, zone_name: str, placement: dict, counts: dict):
    """Pairs nothing new: reports one zone with 12 windows of the given counts and places its counting point."""
    zones = [line_zone(zone_name)]
    activation = format_utc(datetime.now(UTC) - timedelta(hours=3))
    assert post_zone_set(client, device, device_key, zones, activation).status_code == 200
    zones_hash = hash_zone_set(zones, FRAME)
    buckets = [
        count_bucket(zone_name, zones_hash, format_utc(start), counts) for start in five_minute_window_starts(12)
    ]
    assert post_buckets(client, device, device_key, buckets).status_code == 200
    counting_point = Zone.objects.get(device=device, name=zone_name, ended_at=None).counting_point
    for field_name, value in placement.items():
        setattr(counting_point, field_name, value)
    counting_point.save()
    device.is_public = True
    device.save()
    return counting_point


def sign_in_browser(website, client, user) -> None:
    client.force_login(user)
    website.context.add_cookies(
        [{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": website.base_url}]
    )
