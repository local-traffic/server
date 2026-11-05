from django.db.models import QuerySet

from api.api_errors import not_found
from devices.models import CountingPoint, Device, Zone


def visible_devices(account) -> QuerySet[Device]:
    return Device.objects.all() if account.is_staff else Device.objects.filter(owner=account)


def owned_device(account, device_id: str) -> Device:
    device = visible_devices(account).filter(id=device_id).first()
    if device is None:
        raise not_found()
    return device


def owned_counting_point(account, counting_point_id: int) -> CountingPoint:
    counting_point = CountingPoint.objects.filter(device__in=visible_devices(account), id=counting_point_id).first()
    if counting_point is None:
        raise not_found()
    return counting_point


def owned_zone(account, zone_id: int) -> Zone:
    zone = Zone.objects.filter(device__in=visible_devices(account), id=zone_id).first()
    if zone is None:
        raise not_found()
    return zone
