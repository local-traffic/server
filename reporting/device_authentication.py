from devices.device_tokens import hash_device_token
from devices.models import Device, RevokedDeviceKey
from reporting.rejections import ReportRejection


def bad_token() -> ReportRejection:
    return ReportRejection(401, "bad_token", "device token missing or not known")


def device_revoked() -> ReportRejection:
    return ReportRejection(403, "device_revoked", "this device was unpaired, blocked or deleted")


def read_bearer_token(request_headers) -> str:
    auth_scheme, _, device_token = request_headers.get("Authorization", "").partition(" ")
    if auth_scheme != "Bearer" or not device_token:
        raise bad_token()
    return device_token


def authenticate_device(request_headers) -> Device:
    token_hash = hash_device_token(read_bearer_token(request_headers))
    device = Device.objects.filter(token_hash=token_hash).first()
    if device is None:
        if RevokedDeviceKey.objects.filter(token_hash=token_hash).exists():
            raise device_revoked()
        raise bad_token()
    if device.status != Device.Status.ACTIVE:
        raise device_revoked()
    return device
