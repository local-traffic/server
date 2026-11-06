import re
from datetime import timedelta
from urllib.parse import parse_qs

import pytest
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.utils import timezone
from playwright.sync_api import expect

from devices.models import Device
from local_views.models import LocalView
from tests.device_signing import SimulatedDeviceKey, post_snapshot
from tests.report_bodies import line_zone, post_zone_set
from tests.reporting.test_pairing import post_pair
from tests.ui.conftest import sign_in_browser

pytestmark = pytest.mark.ui


@pytest.fixture
def signed_in_owner(website, client, device_owner, transactional_db):
    sign_in_browser(website, client, device_owner)
    return device_owner


def open_page(website, path: str):
    website.goto(f"{website.base_url}{path}")


def sign_in_url_pattern(return_path: str) -> re.Pattern:
    return re.compile(r"/login\?next=" + return_path.replace("/", "(%2F|/)") + "(#.*)?$")


def open_account_menu(website):
    website.get_by_test_id("account-menu-button").click()
    return website.get_by_test_id("account-menu")


@pytest.mark.spec("WEB-MENU-1")
def test_owner_menu_has_devices_account_and_sign_out(website, signed_in_owner):
    open_page(website, "/")

    expect(website.get_by_test_id("top-bar-links").get_by_role("link", name="My devices")).to_be_visible()
    account_menu = open_account_menu(website)
    expect(account_menu.get_by_role("menuitem", name="My devices")).to_be_visible()
    expect(account_menu.get_by_role("menuitem", name="Account")).to_be_visible()
    expect(account_menu.get_by_role("menuitem", name="Sign out")).to_be_visible()
    expect(account_menu.get_by_role("menuitem", name="Admin")).to_have_count(0)


@pytest.mark.spec("WEB-MENU-1")
def test_staff_menu_links_the_admin(website, client, transactional_db):
    sign_in_browser(website, client, User.objects.create_user(username="operator", is_staff=True))
    open_page(website, "/")

    account_menu = open_account_menu(website)

    expect(account_menu.get_by_role("menuitem", name="Admin").locator("a")).to_have_attribute("href", "/admin/")


@pytest.mark.spec("WEB-MENU-1")
def test_sign_out_from_the_menu(website, signed_in_owner):
    open_page(website, "/")

    open_account_menu(website).get_by_role("menuitem", name="Sign out").click()

    expect(website.get_by_role("button", name="Sign in")).to_be_visible()


@pytest.mark.spec("WEB-MENU-2")
def test_narrow_screen_moves_links_into_the_menu(website, signed_in_owner):
    website.set_viewport_size({"width": 400, "height": 800})
    open_page(website, "/")

    expect(website.get_by_test_id("top-bar-links")).to_be_hidden()
    account_menu = open_account_menu(website)
    expect(account_menu.get_by_role("menuitem", name="Map")).to_be_visible()
    expect(account_menu.get_by_role("menuitem", name="My devices")).to_be_visible()


@pytest.mark.spec("WEB-GUARD-1")
def test_signed_out_visitor_of_a_me_page_signs_in_and_returns(website, transactional_db, settings):
    settings.SOCIALACCOUNT_PROVIDERS = {"github": {"APP": {"client_id": "github-client", "secret": "s"}}}
    posted_forms = []
    website.route(
        "**/_allauth/browser/v1/auth/provider/redirect",
        lambda route: posted_forms.append(route.request.post_data) or route.fulfill(status=200, body="redirected"),
    )

    open_page(website, "/me/account")
    expect(website).to_have_url(sign_in_url_pattern("/me/account"))
    website.get_by_role("button", name="Sign in").click()
    website.get_by_role("button", name="Continue with GitHub").click()

    expect(website.get_by_text("redirected")).to_be_visible()
    assert parse_qs(posted_forms[0])["callback_url"] == ["/me/account"]


@pytest.mark.spec("WEB-GUARD-2")
def test_ended_session_on_a_me_page_goes_to_sign_in(website, signed_in_owner, paired_device):
    open_page(website, f"/me/devices/{paired_device.id}")
    expect(website.get_by_role("heading", name="Kodaňská window")).to_be_visible()
    website.wait_for_load_state("networkidle")
    Session.objects.all().delete()

    website.get_by_test_id("public-switch").click()

    expect(website).to_have_url(sign_in_url_pattern(f"/me/devices/{paired_device.id}"))


@pytest.mark.spec("WEB-ACC-1")
def test_account_page_shows_the_account(website, signed_in_owner, paired_device):
    signed_in_owner.socialaccount_set.create(provider="github", uid="17", extra_data={"email": "jana@example.org"})
    signed_in_owner.socialaccount_set.create(provider="google", uid="42", extra_data={})
    open_page(website, "/me/account")

    account_facts = website.get_by_test_id("account-facts")
    expect(account_facts).to_contain_text("Jana N.")
    expect(account_facts).to_contain_text("GitHub")
    expect(account_facts).to_contain_text("jana@example.org")
    expect(account_facts).to_contain_text("no email shared")
    expect(website.get_by_test_id("device-count")).to_have_text("1")
    expect(website.get_by_test_id("local-view-count")).to_have_text("0")
    assert website.console_errors == []


def start_account_deletion(website):
    open_page(website, "/me/account")
    website.get_by_role("button", name="Delete account").click()
    deletion_dialog = website.get_by_role("dialog")
    expect(deletion_dialog).to_contain_text("1 device")
    deletion_dialog.get_by_role("button", name="Continue").click()
    return deletion_dialog


@pytest.mark.spec("WEB-ACC-2")
def test_account_deletion_step_one_can_be_cancelled(website, signed_in_owner, paired_device):
    LocalView.objects.create(slug="kodanska", title="Kodaňská", owner=signed_in_owner, area={})
    open_page(website, "/me/account")

    website.get_by_role("button", name="Delete account").click()
    deletion_dialog = website.get_by_role("dialog")
    expect(deletion_dialog).to_contain_text("1 device")
    expect(deletion_dialog).to_contain_text("1 local view")
    expect(deletion_dialog).to_contain_text("stop reporting")
    deletion_dialog.get_by_role("button", name="Cancel").click()

    expect(deletion_dialog).to_be_hidden()
    assert User.objects.filter(pk=signed_in_owner.pk).exists()


@pytest.mark.spec("WEB-ACC-3")
def test_account_deletion_needs_the_typed_confirmation(website, signed_in_owner, paired_device):
    deletion_dialog = start_account_deletion(website)
    delete_button = deletion_dialog.get_by_role("button", name="Delete everything")

    expect(delete_button).to_be_disabled()
    deletion_dialog.get_by_role("textbox").fill("delete my")
    expect(delete_button).to_be_disabled()
    deletion_dialog.get_by_role("textbox").fill(" Delete My Account ")
    delete_button.click()

    expect(website.get_by_test_id("site-notice")).to_contain_text("Your account and all its data were deleted.")
    expect(website).to_have_url(re.compile(re.escape(website.base_url) + "/(#.*)?$"))
    expect(website.get_by_role("button", name="Sign in")).to_be_visible()
    assert not User.objects.filter(pk=signed_in_owner.pk).exists()


@pytest.mark.spec("WEB-ACC-4")
def test_failed_account_deletion_keeps_the_dialog(website, signed_in_owner, paired_device):
    deletion_dialog = start_account_deletion(website)
    website.route("**/api/v1/me", lambda route: route.fulfill(status=500, body="{}"))

    deletion_dialog.get_by_role("textbox").fill("delete my account")
    deletion_dialog.get_by_role("button", name="Delete everything").click()

    expect(deletion_dialog).to_contain_text("Deleting failed, nothing was deleted. Try again.")
    assert User.objects.filter(pk=signed_in_owner.pk).exists()


@pytest.mark.spec("WEB-MYDEV-1")
def test_my_devices_lists_own_devices(website, signed_in_owner, paired_device):
    Device.objects.create_paired(owner=User.objects.create_user(username="x"), name="Foreign", public_key=b"k" * 32)
    open_page(website, "/me")

    device_rows = website.get_by_test_id("device-row")
    expect(device_rows).to_have_count(1)
    expect(device_rows.first.get_by_role("link", name="Kodaňská window")).to_have_attribute(
        "href", f"/me/devices/{paired_device.id}"
    )
    assert website.console_errors == []


@pytest.mark.spec("WEB-MYDEV-1")
def test_my_devices_without_devices_offers_adding_one(website, signed_in_owner):
    open_page(website, "/me")

    expect(website.get_by_text("No devices yet")).to_be_visible()
    expect(website.get_by_role("button", name="Add device")).to_be_visible()


@pytest.mark.spec("WEB-MYDEV-2")
def test_device_states(website, signed_in_owner):
    now = timezone.now()
    for device_name, status, last_report_at in [
        ("blocked one", Device.Status.BLOCKED, now),
        ("unpaired one", Device.Status.UNPAIRED_BY_DEVICE, now),
        ("new one", Device.Status.ACTIVE, None),
        ("silent one", Device.Status.ACTIVE, now - timedelta(minutes=16)),
        ("busy one", Device.Status.ACTIVE, now - timedelta(minutes=4)),
    ]:
        Device.objects.create(
            owner=signed_in_owner,
            name=device_name,
            public_key=device_name.encode().ljust(32, b"-"),
            status=status,
            last_report_at=last_report_at,
        )
    open_page(website, "/me")

    device_states = website.get_by_test_id("device-state")
    expect(device_states).to_have_count(5)
    expect(device_states.nth(0)).to_have_text("Blocked by the operator")
    expect(device_states.nth(1)).to_have_text("Unpaired on the device")
    expect(device_states.nth(2)).to_have_text("Waiting for the first report")
    expect(device_states.nth(3)).to_contain_text("Not reporting since")
    expect(device_states.nth(4)).to_have_text("Reporting")


@pytest.mark.spec("WEB-MYDEV-3")
def test_public_switch_publishes_and_explains_once(website, signed_in_owner, paired_device):
    open_page(website, "/me")

    website.get_by_test_id("public-switch").click()

    expect(website.get_by_text("Only placed counting points appear on the map.")).to_be_visible()
    paired_device.refresh_from_db()
    assert paired_device.is_public


@pytest.mark.spec("WEB-MYDEV-3")
def test_public_switch_is_disabled_for_a_blocked_device(website, signed_in_owner, paired_device):
    paired_device.status = Device.Status.BLOCKED
    paired_device.save()
    open_page(website, "/me")

    expect(website.get_by_test_id("public-switch").locator("input")).to_be_disabled()


@pytest.mark.spec("WEB-MYDEV-3")
def test_failed_public_switch_goes_back(website, signed_in_owner, paired_device):
    open_page(website, "/me")
    website.route(f"**/api/v1/me/devices/{paired_device.id}", lambda route: route.fulfill(status=500, body="{}"))

    website.get_by_test_id("public-switch").click()

    expect(website.get_by_test_id("public-switch").locator("input")).not_to_be_checked()
    expect(website.get_by_test_id("device-list-error")).to_be_visible()


@pytest.mark.spec("WEB-MYDEV-4")
def test_device_list_reloads(website, signed_in_owner):
    website.clock.install()
    open_page(website, "/me")
    expect(website.get_by_text("No devices yet")).to_be_visible()
    Device.objects.create_paired(owner=signed_in_owner, name="Late window", public_key=b"l" * 32)

    website.clock.run_for(31_000)

    expect(website.get_by_role("link", name="Late window")).to_be_visible()


def create_pairing_link_in_dialog(website, device_name: str = ""):
    website.get_by_role("button", name="Add device").click()
    add_dialog = website.get_by_role("dialog")
    if device_name:
        add_dialog.get_by_label("Device name").fill(device_name)
    add_dialog.get_by_role("button", name="Create pairing link").click()
    expect(add_dialog.get_by_test_id("pairing-code")).to_have_text(re.compile(r"^[A-Z2-9]{4}-[A-Z2-9]{4}$"))
    return add_dialog


@pytest.mark.spec("WEB-ADD-1")
def test_add_device_shows_link_code_and_countdown(website, signed_in_owner, settings):
    open_page(website, "/me")

    add_dialog = create_pairing_link_in_dialog(website, "Window")

    pairing_code = add_dialog.get_by_test_id("pairing-code").inner_text()
    expect(add_dialog.get_by_test_id("pairing-link")).to_have_value(f"{settings.PUBLIC_BASE_URL}/pair/{pairing_code}")
    expect(add_dialog.get_by_role("button", name="Copy link")).to_be_visible()
    expect(add_dialog.get_by_test_id("pairing-countdown")).to_have_text(re.compile(r"^1[45]:\d\d$"))
    expect(add_dialog).to_contain_text("Server")


@pytest.mark.spec("WEB-ADD-2")
def test_add_device_notices_the_pairing(website, signed_in_owner, client):
    open_page(website, "/me")
    add_dialog = create_pairing_link_in_dialog(website, "Window")

    pairing_code = add_dialog.get_by_test_id("pairing-code").inner_text()
    paired_device_id = post_pair(client, pairing_code, SimulatedDeviceKey()).json()["device_id"]

    expect(add_dialog).to_contain_text("Paired as Window")
    expect(add_dialog.get_by_role("link", name="Open device")).to_have_attribute(
        "href", f"/me/devices/{paired_device_id}"
    )
    expect(website.get_by_test_id("device-row")).to_have_count(1)


@pytest.mark.spec("WEB-ADD-2")
def test_expired_link_offers_a_new_one(website, signed_in_owner):
    website.clock.install()
    open_page(website, "/me")
    add_dialog = create_pairing_link_in_dialog(website)
    first_code = add_dialog.get_by_test_id("pairing-code").inner_text()

    website.clock.run_for(15 * 60 * 1000 + 1000)

    expect(add_dialog).to_contain_text("The link expired")
    add_dialog.get_by_role("button", name="New link").click()
    expect(add_dialog.get_by_test_id("pairing-code")).not_to_have_text(first_code)


@pytest.mark.spec("WEB-ADD-3")
def test_closed_dialog_keeps_the_code_valid(website, signed_in_owner, client):
    open_page(website, "/me")
    add_dialog = create_pairing_link_in_dialog(website)
    pairing_code = add_dialog.get_by_test_id("pairing-code").inner_text()

    add_dialog.get_by_role("button", name="Close").click()

    expect(add_dialog).to_be_hidden()
    assert post_pair(client, pairing_code, SimulatedDeviceKey()).status_code == 200


@pytest.mark.spec("WEB-ADD-4")
@pytest.mark.spec("WEB-DEVPG-5")
def test_replace_key_creates_a_code_for_this_device(website, signed_in_owner, paired_device, client):
    open_page(website, f"/me/devices/{paired_device.id}")

    website.get_by_role("button", name="Replace key").click()
    replace_dialog = website.get_by_role("dialog")
    expect(replace_dialog.get_by_label("Device name")).to_have_count(0)
    expect(replace_dialog).to_contain_text("re-flashing the SD card")
    replace_dialog.get_by_role("button", name="Create pairing link").click()
    pairing_code = replace_dialog.get_by_test_id("pairing-code").inner_text()

    assert post_pair(client, pairing_code, SimulatedDeviceKey()).json()["device_id"] == paired_device.id
    expect(replace_dialog).to_contain_text("Paired as Kodaňská window")


@pytest.mark.spec("WEB-DEVPG-5")
def test_replace_key_is_disabled_when_blocked(website, signed_in_owner, paired_device):
    paired_device.status = Device.Status.BLOCKED
    paired_device.save()
    open_page(website, f"/me/devices/{paired_device.id}")

    expect(website.get_by_role("button", name="Replace key")).to_be_disabled()


@pytest.mark.spec("WEB-PAIRPG-1")
def test_pairing_link_page_explains_where_the_link_belongs(website, transactional_db):
    looked_up_codes = []
    website.on("request", lambda request: "/pairing_codes/" in request.url and looked_up_codes.append(request.url))

    open_page(website, "/pair/K7M4-Q2XP")

    expect(website.get_by_test_id("pairing-code")).to_have_text("K7M4-Q2XP")
    expect(website.get_by_role("main")).to_contain_text("Server")
    expect(website.get_by_role("button", name="Copy link")).to_be_visible()
    assert looked_up_codes == []
    assert website.console_errors == []


@pytest.mark.spec("WEB-DEVPG-1")
def test_device_page_renames_the_device(website, signed_in_owner, paired_device):
    open_page(website, f"/me/devices/{paired_device.id}")

    website.get_by_role("button", name="Rename").click()
    name_field = website.get_by_label("Device name")
    name_field.fill("")
    name_field.press("Enter")
    expect(website.get_by_test_id("rename-error")).to_be_visible()
    name_field.fill("Kitchen window")
    name_field.press("Enter")

    expect(website.get_by_role("heading", name="Kitchen window")).to_be_visible()
    paired_device.refresh_from_db()
    assert paired_device.name == "Kitchen window"


@pytest.mark.spec("WEB-DEVPG-1")
def test_escape_cancels_the_rename(website, signed_in_owner, paired_device):
    open_page(website, f"/me/devices/{paired_device.id}")

    website.get_by_role("button", name="Rename").click()
    website.get_by_label("Device name").fill("Other")
    website.get_by_label("Device name").press("Escape")

    expect(website.get_by_role("heading", name="Kodaňská window")).to_be_visible()


@pytest.mark.spec("WEB-DEVPG-2")
def test_device_page_draws_zones_over_the_snapshot(website, signed_in_owner, paired_device, device_key, client):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], "2026-11-05T14:00:00Z")
    post_snapshot(client, paired_device.id, device_key, "2026-11-05T14:30:00Z")
    open_page(website, f"/me/devices/{paired_device.id}")

    scene_preview = website.get_by_test_id("scene-preview")
    expect(scene_preview.locator("img")).to_be_visible()
    expect(scene_preview.get_by_test_id("zone-line")).to_have_count(1)
    expect(scene_preview).to_contain_text("Main")
    expect(scene_preview.get_by_test_id("in-arrow")).to_have_count(1)
    expect(scene_preview.get_by_test_id("out-arrow")).to_have_count(1)


@pytest.mark.spec("WEB-DEVPG-2")
def test_device_page_waits_for_the_first_snapshot(website, signed_in_owner, paired_device, device_key, client):
    website.clock.install()
    open_page(website, f"/me/devices/{paired_device.id}")
    expect(website.get_by_text("Waiting for the first snapshot from the device")).to_be_visible()
    website.wait_for_load_state("networkidle")

    post_zone_set(client, paired_device, device_key, [line_zone("Main")], "2026-11-05T14:00:00Z")
    post_snapshot(client, paired_device.id, device_key, "2026-11-05T14:30:00Z")
    website.clock.run_for(11_000)

    expect(website.get_by_test_id("scene-preview").get_by_test_id("zone-line")).to_have_count(1)


@pytest.mark.spec("WEB-DEVPG-3")
def test_device_page_lists_counting_points(website, signed_in_owner, paired_device, device_key, client):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], "2026-11-05T14:00:00Z")
    open_page(website, f"/me/devices/{paired_device.id}")

    counting_point_rows = website.get_by_test_id("counting-point-row")
    expect(counting_point_rows).to_have_count(1)
    expect(counting_point_rows.first).to_contain_text("Main")
    expect(counting_point_rows.first).to_contain_text("Not placed")


@pytest.mark.spec("WEB-DEVPG-4")
@pytest.mark.parametrize(
    ("status", "banner_text"),
    [
        (Device.Status.UNPAIRED_BY_DEVICE, "This device was unpaired on the device."),
        (Device.Status.BLOCKED, "Blocked by the operator."),
    ],
)
def test_device_page_explains_unpaired_and_blocked(website, signed_in_owner, paired_device, status, banner_text):
    paired_device.status = status
    paired_device.save()
    open_page(website, f"/me/devices/{paired_device.id}")

    expect(website.get_by_test_id("device-banner")).to_contain_text(banner_text)


@pytest.mark.spec("WEB-DEVPG-6")
def test_device_deletion_needs_the_device_name(website, signed_in_owner, paired_device):
    open_page(website, f"/me/devices/{paired_device.id}")

    website.get_by_role("button", name="Delete device").click()
    deletion_dialog = website.get_by_role("dialog")
    delete_button = deletion_dialog.get_by_role("button", name="Delete", exact=True)
    expect(delete_button).to_be_disabled()
    deletion_dialog.get_by_role("textbox").fill("Kodaňská")
    expect(delete_button).to_be_disabled()
    deletion_dialog.get_by_role("textbox").fill("Kodaňská window")
    delete_button.click()

    expect(website).to_have_url(f"{website.base_url}/me")
    expect(website.get_by_test_id("site-notice")).to_contain_text("Kodaňská window and all its data were deleted.")
    assert not Device.objects.filter(pk=paired_device.pk).exists()


@pytest.mark.spec("WEB-DEVPG-7")
def test_foreign_device_page_says_not_found(website, signed_in_owner):
    foreign_device = Device.objects.create_paired(
        owner=User.objects.create_user(username="x"), name="Foreign", public_key=b"k" * 32
    )
    open_page(website, f"/me/devices/{foreign_device.id}")

    expect(website.get_by_text("Device not found")).to_be_visible()
    expect(website.get_by_role("link", name="My devices").last).to_have_attribute("href", "/me")


def report_renamed_zone(client, device, device_key) -> None:
    post_zone_set(client, device, device_key, [line_zone("Main")], "2026-11-05T14:00:00Z")
    post_zone_set(client, device, device_key, [line_zone("Main street")], "2026-11-05T15:00:00Z")


def counting_point_row(website, point_name: str):
    return website.get_by_test_id("counting-point-row").filter(
        has=website.get_by_role("strong").get_by_text(point_name, exact=True)
    )


@pytest.mark.spec("WEB-DEVPG-8")
def test_only_running_counting_points_can_be_placed(website, signed_in_owner, paired_device, device_key, client):
    report_renamed_zone(client, paired_device, device_key)
    post_snapshot(client, paired_device.id, device_key, "2026-11-05T15:30:00Z")
    open_page(website, f"/me/devices/{paired_device.id}")

    expect(counting_point_row(website, "Main").get_by_role("button", name="Place")).to_have_count(0)
    counting_point_row(website, "Main street").get_by_role("button", name="Place").click()

    placement_editor = website.get_by_test_id("placement-editor")
    expect(placement_editor.get_by_test_id("placement-map")).to_be_visible()
    expect(placement_editor.get_by_label("Towards")).to_be_visible()
    expect(placement_editor.get_by_label("Away")).to_be_visible()
    assert website.console_errors == []


@pytest.mark.spec("WEB-DEVPG-9")
def test_placing_a_counting_point(website, signed_in_owner, paired_device, device_key, client):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], "2026-11-05T14:00:00Z")
    open_page(website, f"/me/devices/{paired_device.id}")
    counting_point_row(website, "Main").get_by_role("button", name="Place").click()
    placement_editor = website.get_by_test_id("placement-editor")
    save_button = placement_editor.get_by_role("button", name="Save")

    expect(save_button).to_be_disabled()
    placement_editor.get_by_test_id("placement-map").locator("canvas").click()
    placement_editor.get_by_role("button", name="Turn right").click()
    placement_editor.get_by_role("button", name="Turn right").click()
    expect(placement_editor.get_by_label("Bearing")).to_have_value("30")
    placement_editor.get_by_label("Towards").fill("centre")
    placement_editor.get_by_label("Away").fill("Vršovice")
    save_button.click()

    expect(placement_editor).to_be_hidden()
    expect(counting_point_row(website, "Main")).to_contain_text("Placed")
    placed_point = paired_device.counting_points.get()
    assert placed_point.lat is not None and placed_point.lon is not None
    assert (placed_point.in_bearing_deg, placed_point.in_label, placed_point.out_label) == (30, "centre", "Vršovice")


@pytest.mark.spec("WEB-DEVPG-9")
def test_edit_placement_starts_at_the_placement(website, signed_in_owner, paired_device, device_key, client):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], "2026-11-05T14:00:00Z")
    paired_device.counting_points.update(lat=50.0697, lon=14.4589, in_bearing_deg=90)
    open_page(website, f"/me/devices/{paired_device.id}")

    counting_point_row(website, "Main").get_by_role("button", name="Edit placement").click()
    placement_editor = website.get_by_test_id("placement-editor")
    expect(placement_editor.get_by_label("Bearing")).to_have_value("90")
    placement_editor.get_by_role("button", name="Turn left").click()
    placement_editor.get_by_role("button", name="Save").click()

    expect(placement_editor).to_be_hidden()
    placed_point = paired_device.counting_points.get()
    saved_placement = (round(placed_point.lat, 4), round(placed_point.lon, 4), placed_point.in_bearing_deg)
    assert saved_placement == (50.0697, 14.4589, 75)


@pytest.mark.spec("WEB-DEVPG-10")
def test_point_to_check_explains_and_swaps(website, signed_in_owner, paired_device, device_key, client):
    post_zone_set(client, paired_device, device_key, [line_zone("Main")], "2026-11-05T14:00:00Z")
    paired_device.counting_points.update(
        lat=50.0697, lon=14.4589, in_bearing_deg=90, in_label="centre", out_label="out", needs_check=True
    )
    open_page(website, f"/me/devices/{paired_device.id}")
    expect(counting_point_row(website, "Main")).to_contain_text("Check again")

    counting_point_row(website, "Main").get_by_role("button", name="Edit placement").click()
    placement_editor = website.get_by_test_id("placement-editor")
    expect(placement_editor).to_contain_text("The zone or the device changed.")
    placement_editor.get_by_role("button", name="Swap in and out").click()

    expect(placement_editor.get_by_label("Bearing")).to_have_value("270")
    expect(placement_editor.get_by_label("Towards")).to_have_value("out")
    expect(counting_point_row(website, "Main")).to_contain_text("Placed")
    checked_point = paired_device.counting_points.get()
    assert (checked_point.in_bearing_deg, checked_point.in_label, checked_point.needs_check) == (270, "out", False)


@pytest.mark.spec("WEB-DEVPG-11")
def test_merging_a_renamed_zone_back(website, signed_in_owner, paired_device, device_key, client):
    report_renamed_zone(client, paired_device, device_key)
    open_page(website, f"/me/devices/{paired_device.id}")

    counting_point_row(website, "Main").get_by_role("button", name="Merge into…").click()
    merge_dialog = website.get_by_role("dialog")
    merge_dialog.get_by_role("radio", name="Main street").check()
    merge_dialog.get_by_role("button", name="Merge").click()

    expect(website.get_by_test_id("counting-point-row")).to_have_count(1)
    expect(counting_point_row(website, "Main street")).to_contain_text("Main")
    assert paired_device.counting_points.count() == 1


@pytest.mark.spec("WEB-DEVPG-11")
def test_refused_merge_shows_the_reason(website, signed_in_owner, paired_device, device_key, client):
    report_renamed_zone(client, paired_device, device_key)
    open_page(website, f"/me/devices/{paired_device.id}")
    website.route(
        "**/merge",
        lambda route: route.fulfill(
            status=409,
            content_type="application/json",
            body='{"error": "merge_refused", "message": "the zones overlap in time"}',
        ),
    )

    counting_point_row(website, "Main").get_by_role("button", name="Merge into…").click()
    merge_dialog = website.get_by_role("dialog")
    merge_dialog.get_by_role("radio", name="Main street").check()
    merge_dialog.get_by_role("button", name="Merge").click()

    expect(merge_dialog).to_contain_text("the zones overlap in time")


@pytest.mark.spec("WEB-DEVPG-12")
def test_split_undoes_a_merge(website, signed_in_owner, paired_device, device_key, client):
    report_renamed_zone(client, paired_device, device_key)
    old_point, new_point = paired_device.counting_points.order_by("id")
    client.post(
        f"/api/v1/me/counting_points/{old_point.id}/merge", data={"into": new_point.id}, content_type="application/json"
    )
    open_page(website, f"/me/devices/{paired_device.id}")

    merged_row = counting_point_row(website, "Main street")
    expect(merged_row.get_by_test_id("point-zone")).to_have_count(2)
    first_zone = merged_row.get_by_test_id("point-zone").first
    expect(first_zone).to_contain_text("Main")
    first_zone.get_by_role("button", name="Split off").click()

    expect(website.get_by_test_id("counting-point-row")).to_have_count(2)
    assert paired_device.counting_points.count() == 2
