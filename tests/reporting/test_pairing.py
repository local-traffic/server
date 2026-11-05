import base64
import re

import pytest
import time_machine
from django.contrib.auth.models import User

from devices.models import Device, PairingCode
from devices.pairing_codes import PAIRING_CODE_ALPHABET, create_pairing_code, normalize_pairing_code
from tests.device_signing import SimulatedDeviceKey, build_envelope, post_signed_json

PAIRING_TIME = "2026-11-05T14:30:00Z"


def build_pair_request(pairing_code: str, device_key: SimulatedDeviceKey) -> dict:
    return build_envelope(None, pairing_code=pairing_code, public_key=device_key.public_key_base64)


def post_pair(client, pairing_code: str, device_key: SimulatedDeviceKey):
    return post_signed_json(client, "pair", build_pair_request(pairing_code, device_key), device_key, None)


@pytest.mark.spec("PAIR-CODE-1")
def test_pairing_code_has_eight_characters_from_the_alphabet(device_owner):
    pairing_code = create_pairing_code(device_owner)

    assert len(pairing_code) == 8
    assert set(pairing_code) <= set(PAIRING_CODE_ALPHABET)
    assert len(PAIRING_CODE_ALPHABET) == 31
    assert not set("01ILO") & set(PAIRING_CODE_ALPHABET)


@pytest.mark.spec("PAIR-CODE-2")
@pytest.mark.parametrize("typed_code", ["k7m4 q2xp", "K7M4-Q2XP", "K7M4Q2XP", " k7m4-q2xp "])
def test_pairing_code_input_is_normalized(typed_code):
    assert normalize_pairing_code(typed_code) == "K7M4Q2XP"


@pytest.mark.spec("PAIR-CODE-4")
def test_only_a_hash_of_the_code_is_stored(device_owner):
    pairing_code = create_pairing_code(device_owner)

    stored_code = PairingCode.objects.get()
    assert pairing_code not in stored_code.code_hash
    assert re.fullmatch(r"[0-9a-f]{64}", stored_code.code_hash)


@pytest.mark.spec("PAIR-REQ-5")
def test_pairing_creates_a_private_active_device_for_the_code_owner(client, device_owner, device_key):
    pairing_code = create_pairing_code(device_owner, device_name="Kodaňská window")

    pair_response = post_pair(client, pairing_code, device_key)

    assert pair_response.status_code == 200
    device = Device.objects.get()
    assert device.owner == device_owner
    assert device.name == "Kodaňská window"
    assert bytes(device.public_key) == device_key.public_key_bytes
    assert device.status == Device.Status.ACTIVE
    assert device.badge == Device.Badge.NEW
    assert not device.is_public
    assert re.fullmatch(r"dev_[0-9a-f]{16}", device.id)
    assert PairingCode.objects.get().used_at is not None


@pytest.mark.spec("PAIR-CODE-5")
def test_device_without_a_name_gets_a_numbered_default_name(client, device_owner, device_key):
    post_pair(client, create_pairing_code(device_owner), device_key)

    assert Device.objects.get().name == "Device 1"


@pytest.mark.spec("PAIR-REQ-6")
def test_pairing_answers_device_id_device_name_and_owner_name(client, device_owner, device_key):
    pair_response = post_pair(client, create_pairing_code(device_owner, device_name="Window"), device_key)

    pair_answer = pair_response.json()
    assert pair_answer["device_id"] == Device.objects.get().id
    assert pair_answer["device_name"] == "Window"
    assert pair_answer["owner_name"] == "Jana N."
    assert pair_answer["server_time"].endswith("Z")


@pytest.mark.spec("PAIR-REQ-6")
def test_owner_name_falls_back_to_the_username(client, db, device_key):
    owner_without_names = User.objects.create_user(username="kodanska")

    pair_response = post_pair(client, create_pairing_code(owner_without_names), device_key)

    assert pair_response.json()["owner_name"] == "kodanska"


@pytest.mark.spec("PAIR-CODE-2")
def test_pairing_accepts_the_code_as_typed(client, device_owner, device_key):
    pairing_code = create_pairing_code(device_owner)
    typed_code = f"{pairing_code[:4].lower()}-{pairing_code[4:].lower()}"

    assert post_pair(client, typed_code, device_key).status_code == 200


@pytest.mark.spec("PAIR-REQ-1")
def test_pairing_signed_with_another_key_is_rejected(client, device_owner, device_key):
    pair_request = build_pair_request(create_pairing_code(device_owner), device_key)

    pair_response = post_signed_json(client, "pair", pair_request, SimulatedDeviceKey(), None)

    assert pair_response.status_code == 401
    assert pair_response.json()["error"] == "bad_signature"
    assert not Device.objects.exists()


@pytest.mark.spec("PAIR-REQ-2")
def test_public_key_of_wrong_length_is_rejected(client, device_owner, device_key):
    pair_request = build_pair_request(create_pairing_code(device_owner), device_key)
    pair_request["public_key"] = base64.b64encode(b"short").decode()

    pair_response = post_signed_json(client, "pair", pair_request, device_key, None)

    assert pair_response.status_code == 400
    assert pair_response.json()["error"] == "invalid_field"


@pytest.mark.spec("PAIR-REQ-3")
def test_unknown_code_is_rejected(client, db, device_key):
    pair_response = post_pair(client, "ABCDEFGH", device_key)

    assert pair_response.status_code == 404
    assert pair_response.json()["error"] == "unknown_code"


@pytest.mark.spec("PAIR-CODE-3")
@pytest.mark.spec("PAIR-REQ-3")
def test_code_expires_after_fifteen_minutes(client, device_owner, device_key):
    with time_machine.travel(PAIRING_TIME, tick=False) as traveller:
        pairing_code = create_pairing_code(device_owner)
        traveller.shift(15 * 60 + 1)

        pair_response = post_pair(client, pairing_code, device_key)

    assert pair_response.status_code == 410
    assert pair_response.json()["error"] == "code_expired"


@pytest.mark.spec("PAIR-CODE-3")
@pytest.mark.spec("PAIR-REQ-3")
def test_code_can_be_used_once(client, device_owner, device_key):
    pairing_code = create_pairing_code(device_owner)
    post_pair(client, pairing_code, device_key)

    second_pair_response = post_pair(client, pairing_code, SimulatedDeviceKey())

    assert second_pair_response.status_code == 410
    assert second_pair_response.json()["error"] == "code_used"
    assert Device.objects.count() == 1


@pytest.mark.spec("PAIR-REQ-4")
def test_public_key_of_another_device_is_rejected(client, device_owner, paired_device, device_key):
    pair_response = post_pair(client, create_pairing_code(device_owner), device_key)

    assert pair_response.status_code == 400
    assert pair_response.json()["error"] == "invalid_field"


@pytest.mark.spec("PAIR-RATE-1")
def test_eleventh_pair_attempt_from_one_address_within_ten_minutes_is_refused(client, db, device_key):
    with time_machine.travel(PAIRING_TIME, tick=False):
        attempt_statuses = [post_pair(client, "ABCDEFGH", device_key).status_code for _ in range(11)]

    assert attempt_statuses == [404] * 10 + [429]


@pytest.mark.spec("PAIR-RATE-1")
def test_pair_attempts_are_allowed_again_after_ten_minutes(client, db, device_key):
    with time_machine.travel(PAIRING_TIME, tick=False) as traveller:
        for _ in range(10):
            post_pair(client, "ABCDEFGH", device_key)
        traveller.shift(10 * 60 + 1)

        assert post_pair(client, "ABCDEFGH", device_key).status_code == 404
