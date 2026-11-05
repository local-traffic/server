from django.db.models import QuerySet

from devices.models import CountingPoint, Device


def can_see_private_data(account, device: Device) -> bool:
    return account.is_authenticated and (account.is_staff or device.owner_id == account.id)


def is_device_visible(account, device: Device) -> bool:
    if can_see_private_data(account, device):
        return True
    return device.is_public and device.status != Device.Status.BLOCKED


def public_counting_points() -> QuerySet[CountingPoint]:
    return CountingPoint.objects.filter(
        device__is_public=True, lat__isnull=False, lon__isnull=False, in_bearing_deg__isnull=False, needs_check=False
    ).exclude(device__status=Device.Status.BLOCKED)


def is_counting_point_visible(account, counting_point: CountingPoint) -> bool:
    if can_see_private_data(account, counting_point.device):
        return True
    return public_counting_points().filter(pk=counting_point.pk).exists()
