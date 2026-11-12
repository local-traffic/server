from datetime import datetime, timedelta
from typing import Annotated, Literal

from django.http import HttpRequest
from django.utils import timezone
from django.views.decorators.cache import cache_page
from ninja import Query, Router, Schema
from ninja.decorators import decorate_view
from pydantic import BeforeValidator, Field, model_validator

from api.api_errors import not_found
from devices.models import CountingPoint, Device
from devices.public_visibility import (
    can_see_private_data,
    is_counting_point_visible,
    is_device_visible,
    public_counting_points,
)
from measurements.count_queries import (
    STEP_SECONDS,
    counting_point_changes,
    counting_point_distributions,
    counting_point_steps,
    sparklines,
)
from reporting.envelope import parse_utc_timestamp
from reporting.utc_time import format_utc_timestamp

PUBLIC_CACHE_SECONDS = 60
MAX_STEPS_PER_QUERY = 2500
SPARKLINE_WINDOWS = 24
MAX_DISTRIBUTION_RANGE = timedelta(days=400)
SPEED_BIN_KMH = 5
NOISE_BIN_DB = 5

public_router = Router(tags=["public"])


class RangeQuery(Schema):
    range_start: Annotated[datetime, BeforeValidator(parse_utc_timestamp)] = Field(alias="from")
    range_end: Annotated[datetime, BeforeValidator(parse_utc_timestamp)] = Field(alias="to")

    @model_validator(mode="after")
    def check_range_order(self) -> "RangeQuery":
        if self.range_end <= self.range_start:
            raise ValueError("to must be after from")
        return self


class DistributionsQuery(RangeQuery):
    @model_validator(mode="after")
    def check_range_length(self) -> "DistributionsQuery":
        if self.range_end - self.range_start > MAX_DISTRIBUTION_RANGE:
            raise ValueError(f"at most {MAX_DISTRIBUTION_RANGE.days} days per query")
        return self


class CountsQuery(RangeQuery):
    step: Literal["5m", "1h", "1d"]

    @model_validator(mode="after")
    def check_range(self) -> "CountsQuery":
        if (self.range_end - self.range_start).total_seconds() / STEP_SECONDS[self.step] > MAX_STEPS_PER_QUERY:
            raise ValueError(f"at most {MAX_STEPS_PER_QUERY} steps per query")
        return self


def describe_public_point(counting_point: CountingPoint) -> dict:
    first_zone = counting_point.zones.order_by("active_from").first()
    return {
        "id": counting_point.id,
        "name": counting_point.name,
        "lat": counting_point.lat,
        "lon": counting_point.lon,
        "in_bearing_deg": counting_point.in_bearing_deg,
        "in_label": counting_point.in_label,
        "out_label": counting_point.out_label,
        "zone_type": first_zone.type if first_zone else None,
        "device_id": counting_point.device_id,
        "badge": counting_point.device.badge,
        "ended_at": format_utc_timestamp(counting_point.ended_at) if counting_point.ended_at else None,
    }


def format_step(step: dict) -> dict:
    return step | {"start": format_utc_timestamp(step["start"])}


@public_router.get("/map/counting_points")
@decorate_view(cache_page(PUBLIC_CACHE_SECONDS))
def list_public_counting_points(request: HttpRequest) -> dict:
    map_points = public_counting_points().select_related("device").order_by("id")
    return {"counting_points": [describe_public_point(point) for point in map_points]}


@public_router.get("/map/sparklines")
@decorate_view(cache_page(PUBLIC_CACHE_SECONDS))
def list_sparklines(request: HttpRequest) -> dict:
    point_ids = list(public_counting_points().values_list("id", flat=True))
    sparklines_by_point = sparklines(point_ids, timezone.now(), SPARKLINE_WINDOWS)
    return {
        "sparklines": {
            str(point_id): [format_step(window) for window in point_windows]
            for point_id, point_windows in sparklines_by_point.items()
        }
    }


@public_router.get("/devices/{device_id}")
def show_device(request: HttpRequest, device_id: str) -> dict:
    device = Device.objects.filter(id=device_id).first()
    if device is None or not is_device_visible(request.user, device):
        raise not_found()
    shown_points = device.counting_points.order_by("id")
    if not can_see_private_data(request.user, device):
        shown_points = shown_points.filter(pk__in=public_counting_points())
    return {
        "id": device.id,
        "name": device.name,
        "badge": device.badge,
        "last_report_at": format_utc_timestamp(device.last_report_at) if device.last_report_at else None,
        "counting_points": [describe_public_point(point) for point in shown_points.select_related("device")],
    }


def visible_counting_point(request: HttpRequest, counting_point_id: int) -> CountingPoint:
    counting_point = CountingPoint.objects.select_related("device").filter(id=counting_point_id).first()
    if counting_point is None or not is_counting_point_visible(request.user, counting_point):
        raise not_found()
    return counting_point


@public_router.get("/counting_points/{counting_point_id}/counts")
def show_counts(request: HttpRequest, counting_point_id: int, counts_query: Query[CountsQuery]) -> dict:
    counting_point = visible_counting_point(request, counting_point_id)
    range_start, range_end, step_name = counts_query.range_start, counts_query.range_end, counts_query.step
    return {
        "step_s": STEP_SECONDS[step_name],
        "steps": [
            format_step(step) for step in counting_point_steps(counting_point, range_start, range_end, step_name)
        ],
        "changes": [
            change | {"at": format_utc_timestamp(change["at"])}
            for change in counting_point_changes(counting_point, range_start, range_end)
        ],
    }


@public_router.get("/counting_points/{counting_point_id}/distributions")
def show_distributions(
    request: HttpRequest, counting_point_id: int, distributions_query: Query[DistributionsQuery]
) -> dict:
    counting_point = visible_counting_point(request, counting_point_id)
    return {
        "speed_bin_kmh": SPEED_BIN_KMH,
        "noise_bin_db": NOISE_BIN_DB,
        **counting_point_distributions(counting_point, distributions_query.range_start, distributions_query.range_end),
    }
