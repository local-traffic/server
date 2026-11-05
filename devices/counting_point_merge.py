from django.db import transaction

from api.api_errors import ApiError
from devices.models import CountingPoint, Zone


def zone_lifetimes_overlap(first_zone: Zone, second_zone: Zone) -> bool:
    has_first_ended_before_second = first_zone.ended_at is not None and first_zone.ended_at <= second_zone.active_from
    has_second_ended_before_first = second_zone.ended_at is not None and second_zone.ended_at <= first_zone.active_from
    return not (has_first_ended_before_second or has_second_ended_before_first)


def merge_refusal_reason(source_point: CountingPoint, target_point: CountingPoint) -> str | None:
    if source_point.device_id != target_point.device_id or source_point.pk == target_point.pk:
        return "counting points must be two different points of the same device"
    source_zones, target_zones = list(source_point.zones.all()), list(target_point.zones.all())
    if len({zone.type for zone in source_zones + target_zones}) > 1:
        return "line and polygon zones can't share a counting point"
    if any(zone_lifetimes_overlap(source, target) for source in source_zones for target in target_zones):
        return "the zones existed at the same time"
    return None


def merge_candidates(source_point: CountingPoint) -> list[CountingPoint]:
    device_points = CountingPoint.objects.filter(device_id=source_point.device_id).exclude(pk=source_point.pk)
    return [point for point in device_points.order_by("name") if merge_refusal_reason(source_point, point) is None]


def refresh_counting_point_end(counting_point: CountingPoint) -> None:
    zone_ends = [zone.ended_at for zone in counting_point.zones.all()]
    counting_point.ended_at = None if None in zone_ends else max(zone_ends)
    counting_point.save(update_fields=["ended_at"])


@transaction.atomic
def merge_counting_points(source_point: CountingPoint, target_point: CountingPoint) -> CountingPoint:
    refusal_reason = merge_refusal_reason(source_point, target_point)
    if refusal_reason:
        raise ApiError(409, "merge_refused", refusal_reason)
    source_point.zones.update(counting_point=target_point)
    source_point.delete()
    target_point.needs_check = True
    target_point.save(update_fields=["needs_check"])
    refresh_counting_point_end(target_point)
    return target_point


@transaction.atomic
def split_zone(zone: Zone) -> CountingPoint:
    previous_point = zone.counting_point
    if previous_point.zones.count() < 2:
        raise ApiError(409, "split_refused", "the zone is the only zone of its counting point")
    own_point = CountingPoint.objects.create(device_id=zone.device_id, name=zone.name)
    zone.counting_point = own_point
    zone.save(update_fields=["counting_point"])
    refresh_counting_point_end(own_point)
    refresh_counting_point_end(previous_point)
    return own_point
