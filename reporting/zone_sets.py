from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from devices.models import Device
from devices.zone_lifecycle import apply_zone_set_activation
from reporting.envelope import UtcTimestamp
from reporting.models import ZoneSet, ZoneSetActivation
from reporting.rejections import ReportRejection

NormalizedCoordinate = Annotated[float, Field(ge=0, le=1)]
MAX_ZONES_PER_SET = 100
MAX_POINTS_PER_ZONE = 100


class ZoneDefinition(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: Literal["line", "polygon"]
    geometry: list[tuple[NormalizedCoordinate, NormalizedCoordinate]] = Field(max_length=MAX_POINTS_PER_ZONE)
    trigger_classes: list[Annotated[str, Field(min_length=1, max_length=32)]] | None = None

    @model_validator(mode="after")
    def check_point_count(self) -> "ZoneDefinition":
        if self.type == "line" and len(self.geometry) != 2:
            raise ValueError("a line zone has exactly 2 points")
        if self.type == "polygon" and len(self.geometry) < 3:
            raise ValueError("a polygon zone has at least 3 points")
        return self


class FrameSize(BaseModel):
    width: int = Field(gt=0, le=20000)
    height: int = Field(gt=0, le=20000)


class ReportedZoneSet(BaseModel):
    zone_set_hash: str = Field(min_length=1, max_length=80)
    active_from: UtcTimestamp
    frame: FrameSize
    zones: list[ZoneDefinition] = Field(max_length=MAX_ZONES_PER_SET)

    @model_validator(mode="after")
    def check_unique_zone_names(self) -> "ReportedZoneSet":
        zone_names = [zone.name for zone in self.zones]
        if len(zone_names) != len(set(zone_names)):
            raise ValueError("zone names must be unique within a zone set")
        return self


def store_zone_set(device: Device, reported_zone_set: ReportedZoneSet) -> ZoneSet:
    reported_frame = reported_zone_set.frame.model_dump()
    reported_zones = [zone.model_dump(mode="json") for zone in reported_zone_set.zones]
    zone_set, was_created = ZoneSet.objects.get_or_create(
        device=device,
        zone_set_hash=reported_zone_set.zone_set_hash,
        defaults={"frame": reported_frame, "zones": reported_zones},
    )
    if not was_created and (zone_set.frame, zone_set.zones) != (reported_frame, reported_zones):
        raise ReportRejection(409, "zone_set_conflict", "this zone_set_hash was sent before with other content")
    return zone_set


def latest_activation(device: Device) -> ZoneSetActivation | None:
    return (
        ZoneSetActivation.objects.filter(zone_set__device=device)
        .select_related("zone_set")
        .order_by("-active_from")
        .first()
    )


def activate_zone_set(device: Device, reported_zone_set: ReportedZoneSet, received_at: datetime) -> bool:
    """Returns whether the activation is new; the same zone set and active_from again is a duplicate."""
    zone_set = store_zone_set(device, reported_zone_set)
    if zone_set.activations.filter(active_from=reported_zone_set.active_from).exists():
        return False
    previous_activation = latest_activation(device)
    if previous_activation and reported_zone_set.active_from <= previous_activation.active_from:
        raise ReportRejection(409, "zone_set_out_of_order", "active_from is not after the latest zone set")
    activation = ZoneSetActivation.objects.create(
        zone_set=zone_set, active_from=reported_zone_set.active_from, received_at=received_at
    )
    apply_zone_set_activation(device, previous_activation.zone_set if previous_activation else None, activation)
    return True
