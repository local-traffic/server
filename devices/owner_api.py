from django.conf import settings
from django.http import FileResponse, HttpRequest
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.security import django_auth
from pydantic import Field

from api.api_errors import not_found
from devices.counting_point_merge import merge_candidates, merge_counting_points, split_zone
from devices.models import CountingPoint, Device, PairingCode
from devices.owner_access import owned_counting_point, owned_device, owned_zone, visible_devices
from devices.pairing_codes import (
    PAIRING_CODE_LIFETIME,
    create_pairing_code,
    format_pairing_code,
    hash_pairing_code,
)
from devices.snapshot_files import scene_snapshot_path
from reporting.utc_time import format_utc_timestamp
from reporting.zone_sets import latest_activation

owner_router = Router(auth=django_auth, tags=["owner"])


def format_optional_timestamp(moment) -> str | None:
    return format_utc_timestamp(moment) if moment else None


def describe_device(device: Device) -> dict:
    return {
        "id": device.id,
        "name": device.name,
        "status": device.status,
        "badge": device.badge,
        "is_public": device.is_public,
        "last_report_at": format_optional_timestamp(device.last_report_at),
        "software_version": device.software_version,
    }


def describe_counting_point(counting_point: CountingPoint) -> dict:
    point_zones = list(counting_point.zones.order_by("active_from"))
    return {
        "id": counting_point.id,
        "name": counting_point.name,
        "zone_type": point_zones[0].type if point_zones else None,
        "lat": counting_point.lat,
        "lon": counting_point.lon,
        "in_bearing_deg": counting_point.in_bearing_deg,
        "in_label": counting_point.in_label,
        "out_label": counting_point.out_label,
        "needs_check": counting_point.needs_check,
        "ended_at": format_optional_timestamp(counting_point.ended_at),
        "zones": [
            {
                "id": zone.id,
                "name": zone.name,
                "active_from": format_utc_timestamp(zone.active_from),
                "ended_at": format_optional_timestamp(zone.ended_at),
            }
            for zone in point_zones
        ],
    }


class DeviceChange(Schema):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    is_public: bool | None = None


class PairingCodeRequest(Schema):
    device_name: str = Field(default="", max_length=100)
    target_device: str | None = None


class PlacementChange(Schema):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    in_bearing_deg: float = Field(ge=0, lt=360)
    in_label: str = Field(default="", max_length=60)
    out_label: str = Field(default="", max_length=60)


class MergeTarget(Schema):
    into: int


@owner_router.get("/devices")
def list_owned_devices(request: HttpRequest) -> dict:
    return {"devices": [describe_device(device) for device in visible_devices(request.user).order_by("created_at")]}


@owner_router.patch("/devices/{device_id}")
def change_device(request: HttpRequest, device_id: str, device_change: DeviceChange) -> dict:
    device = owned_device(request.user, device_id)
    changed_fields = device_change.model_dump(exclude_none=True)
    for field_name, new_value in changed_fields.items():
        setattr(device, field_name, new_value)
    if changed_fields:
        device.save(update_fields=list(changed_fields))
    return describe_device(device)


@owner_router.delete("/devices/{device_id}", response={204: None})
def delete_device(request: HttpRequest, device_id: str):
    owned_device(request.user, device_id).delete_with_all_data()
    return Status(204, None)


@owner_router.post("/pairing_codes", response={201: dict})
def create_device_pairing_code(request: HttpRequest, pairing_code_request: PairingCodeRequest):
    target_device = None
    if pairing_code_request.target_device:
        target_device = owned_device(request.user, pairing_code_request.target_device)
    pairing_code = format_pairing_code(
        create_pairing_code(request.user, pairing_code_request.device_name, target_device)
    )
    return Status(
        201,
        {
            "code": pairing_code,
            "link": f"{settings.PUBLIC_BASE_URL}/pair/{pairing_code}",
            "expires_in_s": int(PAIRING_CODE_LIFETIME.total_seconds()),
        },
    )


@owner_router.get("/pairing_codes/{pairing_code}")
def show_pairing_code_status(request: HttpRequest, pairing_code: str) -> dict:
    owned_code = PairingCode.objects.filter(owner=request.user, code_hash=hash_pairing_code(pairing_code)).first()
    if owned_code is None:
        raise not_found()
    if owned_code.used_at is not None:
        return {"status": "paired", "device_id": owned_code.paired_device_id}
    if owned_code.expires_at <= timezone.now():
        return {"status": "expired", "device_id": None}
    return {"status": "waiting", "device_id": None}


@owner_router.get("/devices/{device_id}/snapshot")
def download_scene_snapshot(request: HttpRequest, device_id: str):
    snapshot_path = scene_snapshot_path(owned_device(request.user, device_id).id)
    if not snapshot_path.exists():
        raise not_found()
    snapshot_response = FileResponse(snapshot_path.open("rb"), content_type="image/jpeg")
    snapshot_response["Cache-Control"] = "private, no-store"
    return snapshot_response


@owner_router.get("/devices/{device_id}/zones")
def show_current_zone_set(request: HttpRequest, device_id: str) -> dict:
    current_activation = latest_activation(owned_device(request.user, device_id))
    if current_activation is None:
        raise not_found()
    current_zone_set = current_activation.zone_set
    return {
        "zone_set_hash": current_zone_set.zone_set_hash,
        "active_from": format_utc_timestamp(current_activation.active_from),
        "frame": current_zone_set.frame,
        "zones": current_zone_set.zones,
    }


@owner_router.get("/devices/{device_id}/counting_points")
def list_device_counting_points(request: HttpRequest, device_id: str) -> dict:
    device = owned_device(request.user, device_id)
    return {"counting_points": [describe_counting_point(point) for point in device.counting_points.order_by("id")]}


@owner_router.put("/counting_points/{counting_point_id}/placement")
def place_counting_point(request: HttpRequest, counting_point_id: int, placement_change: PlacementChange) -> dict:
    counting_point = owned_counting_point(request.user, counting_point_id)
    for field_name, new_value in placement_change.model_dump().items():
        setattr(counting_point, field_name, new_value)
    counting_point.needs_check = False
    counting_point.save()
    return describe_counting_point(counting_point)


@owner_router.post("/counting_points/{counting_point_id}/flip")
def flip_counting_point_arrow(request: HttpRequest, counting_point_id: int) -> dict:
    counting_point = owned_counting_point(request.user, counting_point_id)
    if counting_point.in_bearing_deg is not None:
        counting_point.in_bearing_deg = (counting_point.in_bearing_deg + 180) % 360
    counting_point.in_label, counting_point.out_label = counting_point.out_label, counting_point.in_label
    counting_point.needs_check = False
    counting_point.save()
    return describe_counting_point(counting_point)


@owner_router.get("/counting_points/{counting_point_id}/merge_candidates")
def list_merge_candidates(request: HttpRequest, counting_point_id: int) -> dict:
    source_point = owned_counting_point(request.user, counting_point_id)
    return {"counting_points": [describe_counting_point(point) for point in merge_candidates(source_point)]}


@owner_router.post("/counting_points/{counting_point_id}/merge")
def merge_counting_point(request: HttpRequest, counting_point_id: int, merge_target: MergeTarget) -> dict:
    source_point = owned_counting_point(request.user, counting_point_id)
    target_point = owned_counting_point(request.user, merge_target.into)
    return describe_counting_point(merge_counting_points(source_point, target_point))


@owner_router.post("/zones/{zone_id}/split")
def split_zone_off(request: HttpRequest, zone_id: int) -> dict:
    return describe_counting_point(split_zone(owned_zone(request.user, zone_id)))
