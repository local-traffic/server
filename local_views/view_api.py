import re
from typing import Annotated, Literal

from django.db import IntegrityError, transaction
from django.http import HttpRequest
from django.views.decorators.cache import cache_page
from ninja import Router, Schema, Status
from ninja.decorators import decorate_view
from ninja.security import django_auth
from pydantic import Field, field_validator

from api.api_errors import ApiError, not_found
from devices.models import Device
from devices.public_visibility import public_counting_points
from local_views.area_geometry import is_point_in_area
from local_views.models import LocalView
from measurements.public_api import PUBLIC_CACHE_SECONDS, describe_public_point

SLUG_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{2,59}")
RESERVED_SLUGS = {"api", "accounts", "admin", "me", "d", "pair", "login", "static", "media"}
MAX_AREA_POSITIONS = 500

Longitude = Annotated[float, Field(ge=-180, le=180)]
Latitude = Annotated[float, Field(ge=-90, le=90)]


class PolygonArea(Schema):
    type: Literal["Polygon"]
    coordinates: list[
        Annotated[list[tuple[Longitude, Latitude]], Field(min_length=4, max_length=MAX_AREA_POSITIONS)]
    ] = Field(min_length=1, max_length=1)

    @field_validator("coordinates")
    @classmethod
    def check_closed_ring(cls, coordinates: list) -> list:
        if coordinates[0][0] != coordinates[0][-1]:
            raise ValueError("the polygon ring must end at its first position")
        return coordinates


class LocalViewChange(Schema):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    area: PolygonArea | None = None


class NewLocalView(Schema):
    slug: str
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=2000)
    area: PolygonArea

    @field_validator("slug")
    @classmethod
    def check_slug(cls, slug: str) -> str:
        if not SLUG_PATTERN.fullmatch(slug) or slug in RESERVED_SLUGS:
            raise ValueError("3-60 lowercase letters, digits and dashes, not a reserved word")
        return slug


def describe_local_view(local_view: LocalView) -> dict:
    return {
        "slug": local_view.slug,
        "title": local_view.title,
        "description": local_view.description,
        "area": local_view.area,
    }


def counting_points_in_area(area: dict) -> list[dict]:
    return [
        describe_public_point(point)
        for point in public_counting_points().select_related("device").order_by("id")
        if is_point_in_area(point.lon, point.lat, area)
    ]


def owned_local_view(account, slug: str) -> LocalView:
    local_views = LocalView.objects.all() if account.is_staff else LocalView.objects.filter(owner=account)
    local_view = local_views.filter(slug=slug).first()
    if local_view is None:
        raise not_found()
    return local_view


public_view_router = Router(tags=["local views"])
owner_view_router = Router(auth=django_auth, tags=["local views"])


@public_view_router.get("/views/{slug}")
@decorate_view(cache_page(PUBLIC_CACHE_SECONDS))
def show_local_view(request: HttpRequest, slug: str) -> dict:
    local_view = LocalView.objects.filter(slug=slug).first()
    if local_view is None:
        raise not_found()
    return describe_local_view(local_view) | {"counting_points": counting_points_in_area(local_view.area)}


@owner_view_router.get("/views")
def list_owned_views(request: HttpRequest) -> dict:
    return {"views": [describe_local_view(view) for view in LocalView.objects.filter(owner=request.user)]}


@owner_view_router.post("/views", response={201: dict})
def create_local_view(request: HttpRequest, new_view: NewLocalView):
    if not Device.objects.filter(owner=request.user).exists():
        raise ApiError(403, "forbidden", "local views can be created by owners of at least one device")
    try:
        with transaction.atomic():
            local_view = LocalView.objects.create(owner=request.user, **new_view.model_dump())
    except IntegrityError as duplicate_slug:
        raise ApiError(409, "slug_taken", "this address is taken") from duplicate_slug
    return Status(201, describe_local_view(local_view))


@owner_view_router.patch("/views/{slug}")
def change_local_view(request: HttpRequest, slug: str, view_change: LocalViewChange) -> dict:
    local_view = owned_local_view(request.user, slug)
    for field_name, new_value in view_change.model_dump(exclude_none=True).items():
        setattr(local_view, field_name, new_value)
    local_view.save()
    return describe_local_view(local_view)


@owner_view_router.delete("/views/{slug}", response={204: None})
def delete_local_view(request: HttpRequest, slug: str):
    owned_local_view(request.user, slug).delete()
    return Status(204, None)
