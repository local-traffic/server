import base64
import binascii

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from devices.models import Device, RevokedDeviceKey
from reporting.rejections import ReportRejection, bad_signature


def is_signature_valid(public_key_bytes: bytes, signed_message: bytes, signature_base64: str) -> bool:
    try:
        signature_bytes = base64.b64decode(signature_base64, validate=True)
        Ed25519PublicKey.from_public_bytes(bytes(public_key_bytes)).verify(signature_bytes, signed_message)
    except (binascii.Error, ValueError, InvalidSignature):
        return False
    return True


def device_revoked() -> ReportRejection:
    return ReportRejection(403, "device_revoked", "this device was unpaired, blocked or deleted")


def is_signed_by_deleted_device(device_id: str, signed_message: bytes, signature_base64: str) -> bool:
    revoked_public_keys = RevokedDeviceKey.objects.filter(device_id=device_id).values_list("public_key", flat=True)
    return any(is_signature_valid(public_key, signed_message, signature_base64) for public_key in revoked_public_keys)


def authenticate_device(request_headers, signed_message: bytes) -> Device:
    device_id = request_headers.get("X-Device-Id", "")
    signature_base64 = request_headers.get("X-Signature", "")
    if not device_id or not signature_base64:
        raise bad_signature()
    device = Device.objects.filter(id=device_id).first()
    if device is None:
        if is_signed_by_deleted_device(device_id, signed_message, signature_base64):
            raise device_revoked()
        raise ReportRejection(401, "unknown_device", "no device with this id")
    if not is_signature_valid(device.public_key, signed_message, signature_base64):
        raise bad_signature()
    if device.status != Device.Status.ACTIVE:
        raise device_revoked()
    return device
