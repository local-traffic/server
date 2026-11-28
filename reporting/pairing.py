from datetime import datetime, timedelta

from django.db import transaction
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from devices.device_tokens import generate_device_token, hash_device_token
from devices.models import Device, PairAttempt, PairingCode
from devices.pairing_codes import hash_pairing_code
from reporting.device_authentication import device_revoked
from reporting.device_endpoints import MAX_JSON_BODY_BYTES, client_address, read_post_body, store_report_request
from reporting.envelope import PairRequest, parse_json_object, validate_report_body
from reporting.rejections import ReportRejection
from reporting.utc_time import format_utc_timestamp

PAIR_ATTEMPT_WINDOW = timedelta(minutes=10)
MAX_PAIR_ATTEMPTS_PER_WINDOW = 10


def count_pair_attempt(attempting_address: str, attempted_at: datetime) -> None:
    window_start = attempted_at - PAIR_ATTEMPT_WINDOW
    PairAttempt.objects.filter(attempted_at__lte=window_start).delete()
    recent_attempt_count = PairAttempt.objects.filter(client_address=attempting_address).count()
    PairAttempt.objects.create(client_address=attempting_address, attempted_at=attempted_at)
    if recent_attempt_count >= MAX_PAIR_ATTEMPTS_PER_WINDOW:
        raise ReportRejection(429, "too_many_attempts", "too many pairing attempts, wait a few minutes")


def find_usable_pairing_code(typed_code: str, now: datetime) -> PairingCode:
    pairing_code = PairingCode.objects.select_for_update().filter(code_hash=hash_pairing_code(typed_code)).first()
    if pairing_code is None:
        raise ReportRejection(404, "unknown_code", "pairing code not found, check it or create a new one")
    if pairing_code.used_at is not None:
        raise ReportRejection(410, "code_used", "pairing code was already used, create a new one")
    if pairing_code.expires_at <= now:
        raise ReportRejection(410, "code_expired", "pairing code expired, create a new one")
    return pairing_code


def owner_display_name(owner) -> str:
    if owner.first_name and owner.last_name:
        return f"{owner.first_name} {owner.last_name[0]}."
    return owner.first_name or owner.username


def default_device_name(owner) -> str:
    return f"Device {owner.devices.count() + 1}"


def replace_device_key(target_device: Device, token_hash: str) -> Device:
    if target_device.status == Device.Status.BLOCKED:
        raise device_revoked()
    target_device.replace_key(token_hash)
    return target_device


def create_owner_device(pairing_code: PairingCode, token_hash: str) -> Device:
    owner = pairing_code.owner
    return Device.objects.create_paired(
        owner=owner, name=pairing_code.device_name or default_device_name(owner), token_hash=token_hash
    )


def pair_device(pairing_code: PairingCode, token_hash: str, now: datetime) -> Device:
    if pairing_code.target_device is not None:
        device = replace_device_key(pairing_code.target_device, token_hash)
    else:
        device = create_owner_device(pairing_code, token_hash)
    pairing_code.used_at = now
    pairing_code.paired_device = device
    pairing_code.save(update_fields=["used_at", "paired_device"])
    return device


@transaction.atomic
def pair_with_code(pair_request: PairRequest, body_bytes: bytes, device_token: str, now: datetime) -> Device:
    pairing_code = find_usable_pairing_code(pair_request.pairing_code, now)
    device = pair_device(pairing_code, hash_device_token(device_token), now)
    store_report_request(device, "pair", body_bytes, now, pair_request, 200)
    return device


@csrf_exempt
def receive_pair_request(request: HttpRequest) -> JsonResponse:
    now = timezone.now()
    try:
        count_pair_attempt(client_address(request), now)
        body_bytes = read_post_body(request, MAX_JSON_BODY_BYTES)
        pair_request = validate_report_body(PairRequest, parse_json_object(body_bytes))
        device_token = generate_device_token()
        device = pair_with_code(pair_request, body_bytes, device_token, now)
    except ReportRejection as rejection:
        return rejection.as_response()
    return JsonResponse(
        {
            "device_id": device.id,
            "device_token": device_token,
            "device_name": device.name,
            "owner_name": owner_display_name(device.owner),
            "server_time": format_utc_timestamp(now),
        }
    )
