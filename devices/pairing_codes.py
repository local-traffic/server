import hashlib
import re
import secrets
from datetime import timedelta

from django.utils import timezone

from devices.models import Device, PairingCode

PAIRING_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
PAIRING_CODE_LENGTH = 8
PAIRING_CODE_LIFETIME = timedelta(minutes=15)


def normalize_pairing_code(typed_code: str) -> str:
    return re.sub(r"[\s-]", "", typed_code).upper()


def hash_pairing_code(typed_code: str) -> str:
    return hashlib.sha256(normalize_pairing_code(typed_code).encode()).hexdigest()


def create_pairing_code(owner, device_name: str = "", target_device: Device | None = None) -> str:
    pairing_code = "".join(secrets.choice(PAIRING_CODE_ALPHABET) for _ in range(PAIRING_CODE_LENGTH))
    PairingCode.objects.create(
        code_hash=hash_pairing_code(pairing_code),
        owner=owner,
        device_name=device_name,
        target_device=target_device,
        expires_at=timezone.now() + PAIRING_CODE_LIFETIME,
    )
    return pairing_code


def format_pairing_code(pairing_code: str) -> str:
    return f"{pairing_code[:4]}-{pairing_code[4:]}"
