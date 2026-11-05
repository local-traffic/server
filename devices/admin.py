from django.contrib import admin

from devices.models import CountingPoint, Device, PairingCode, RevokedDeviceKey, Zone
from devices.scene_preview import render_scene_preview
from devices.snapshot_files import scene_snapshot_path
from reporting.zone_sets import latest_activation


class CountingPointInline(admin.TabularInline):
    model = CountingPoint
    extra = 0
    fields = ["name", "lat", "lon", "in_bearing_deg", "in_label", "out_label", "needs_check", "ended_at"]
    readonly_fields = ["ended_at"]


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ["name", "id", "owner", "status", "badge", "is_public", "last_report_at", "software_version"]
    list_filter = ["badge", "status", "is_public", "software_version"]
    search_fields = ["name", "id", "owner__username"]
    readonly_fields = ["id", "public_key_hex", "status", "created_at", "paired_at", "last_report_at", "scene_preview"]
    exclude = ["public_key"]
    inlines = [CountingPointInline]
    actions = ["mark_verified", "mark_flagged", "reset_to_new", "block_devices", "unblock_devices"]

    @admin.display(description="public key")
    def public_key_hex(self, device: Device) -> str:
        return bytes(device.public_key).hex()

    @admin.display(description="latest snapshot with zones")
    def scene_preview(self, device: Device) -> str:
        current_activation = latest_activation(device)
        if not scene_snapshot_path(device.id).exists() or current_activation is None:
            return "no snapshot or zones yet"
        return render_scene_preview(f"/api/v1/me/devices/{device.id}/snapshot", current_activation.zone_set)

    @admin.action(description="Mark verified")
    def mark_verified(self, request, selected_devices) -> None:
        selected_devices.update(badge=Device.Badge.VERIFIED)

    @admin.action(description="Mark flagged")
    def mark_flagged(self, request, selected_devices) -> None:
        selected_devices.update(badge=Device.Badge.FLAGGED)

    @admin.action(description="Reset badge to new")
    def reset_to_new(self, request, selected_devices) -> None:
        selected_devices.update(badge=Device.Badge.NEW)

    @admin.action(description="Block (revoke key, hide from public)")
    def block_devices(self, request, selected_devices) -> None:
        for device in selected_devices:
            device.block()

    @admin.action(description="Unblock")
    def unblock_devices(self, request, selected_devices) -> None:
        for device in selected_devices.filter(status=Device.Status.BLOCKED):
            device.unblock()


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ["name", "device", "type", "counting_point", "active_from", "ended_at"]
    list_filter = ["type"]
    readonly_fields = ["device", "name", "type", "active_from", "ended_at"]


@admin.register(RevokedDeviceKey)
class RevokedDeviceKeyAdmin(admin.ModelAdmin):
    list_display = ["device_id", "reason", "revoked_at"]
    list_filter = ["reason"]


@admin.register(PairingCode)
class PairingCodeAdmin(admin.ModelAdmin):
    list_display = ["owner", "device_name", "target_device", "created_at", "expires_at", "used_at"]
    exclude = ["code_hash"]

    def has_add_permission(self, request) -> bool:
        return False
