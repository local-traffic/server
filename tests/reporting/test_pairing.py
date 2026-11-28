import re

import pytest
import time_machine
from django.contrib.auth.models import User

from devices.device_tokens import hash_device_token
from devices.models import Device, PairingCode
from devices.pairing_codes import PAIRING_CODE_ALPHABET, create_pairing_code, normalize_pairing_code
from tests.device_tokens import build_envelope, post_device_json

PAIRING_TIME = "2026-11-05T14:30:00Z"


def post_pair(client, pairing_code: str):
    return post_device_json(client, "pair", build_envelope(pairing_code=pairing_code), None)


@pytest.mark.spec("SR-60")
def test_pairing_code_has_eight_characters_from_the_alphabet(device_owner):
    pairing_code = create_pairing_code(device_owner)

    assert len(pairing_code) == 8
    assert set(pairing_code) <= set(PAIRING_CODE_ALPHABET)
    assert len(PAIRING_CODE_ALPHABET) == 31
    assert not set("01ILO") & set(PAIRING_CODE_ALPHABET)


@pytest.mark.spec("SR-60")
@pytest.mark.parametrize("typed_code", ["k7m4 q2xp", "K7M4-Q2XP", "K7M4Q2XP", " k7m4-q2xp "])
def test_pairing_code_input_is_normalized(typed_code):
    assert normalize_pairing_code(typed_code) == "K7M4Q2XP"


@pytest.mark.spec("SR-60")
def test_only_a_hash_of_the_code_is_stored(device_owner):
    pairing_code = create_pairing_code(device_owner)

    stored_code = PairingCode.objects.get()
    assert pairing_code not in stored_code.code_hash
    assert re.fullmatch(r"[0-9a-f]{64}", stored_code.code_hash)


@pytest.mark.spec("SR-60")
def test_pairing_creates_a_private_active_device_for_the_code_owner(client, device_owner):
    pairing_code = create_pairing_code(device_owner, device_name="Kodaňská window")

    pair_response = post_pair(client, pairing_code)

    assert pair_response.status_code == 200
    device = Device.objects.get()
    assert device.owner == device_owner
    assert device.name == "Kodaňská window"
    assert device.token_hash == hash_device_token(pair_response.json()["device_token"])
    assert device.status == Device.Status.ACTIVE
    assert device.badge == Device.Badge.NEW
    assert not device.is_public
    assert re.fullmatch(r"dev_[0-9a-f]{16}", device.id)
    assert PairingCode.objects.get().used_at is not None


@pytest.mark.spec("SR-60")
def test_device_without_a_name_gets_a_numbered_default_name(client, device_owner):
    post_pair(client, create_pairing_code(device_owner))

    assert Device.objects.get().name == "Device 1"


@pytest.mark.spec("SR-60")
def test_pairing_answers_device_id_token_device_name_and_owner_name(client, device_owner):
    pair_response = post_pair(client, create_pairing_code(device_owner, device_name="Window"))

    pair_answer = pair_response.json()
    assert pair_answer["device_id"] == Device.objects.get().id
    assert len(pair_answer["device_token"]) >= 43
    assert pair_answer["device_name"] == "Window"
    assert pair_answer["owner_name"] == "Jana N."
    assert pair_answer["server_time"].endswith("Z")


@pytest.mark.spec("SR-60")
def test_owner_name_falls_back_to_the_username(client, db):
    owner_without_names = User.objects.create_user(username="kodanska")

    pair_response = post_pair(client, create_pairing_code(owner_without_names))

    assert pair_response.json()["owner_name"] == "kodanska"


@pytest.mark.spec("SR-60")
def test_pairing_accepts_the_code_as_typed(client, device_owner):
    pairing_code = create_pairing_code(device_owner)
    typed_code = f"{pairing_code[:4].lower()}-{pairing_code[4:].lower()}"

    assert post_pair(client, typed_code).status_code == 200


@pytest.mark.spec("SR-60")
def test_unknown_code_is_rejected(client, db):
    pair_response = post_pair(client, "ABCDEFGH")

    assert pair_response.status_code == 404
    assert pair_response.json()["error"] == "unknown_code"


@pytest.mark.spec("SR-60")
def test_code_expires_after_fifteen_minutes(client, device_owner):
    with time_machine.travel(PAIRING_TIME, tick=False) as traveller:
        pairing_code = create_pairing_code(device_owner)
        traveller.shift(15 * 60 + 1)

        pair_response = post_pair(client, pairing_code)

    assert pair_response.status_code == 410
    assert pair_response.json()["error"] == "code_expired"


@pytest.mark.spec("SR-60")
def test_code_can_be_used_once(client, device_owner):
    pairing_code = create_pairing_code(device_owner)
    post_pair(client, pairing_code)

    second_pair_response = post_pair(client, pairing_code)

    assert second_pair_response.status_code == 410
    assert second_pair_response.json()["error"] == "code_used"
    assert Device.objects.count() == 1


@pytest.mark.spec("SR-60")
def test_every_pairing_gets_its_own_token(client, device_owner):
    first_answer = post_pair(client, create_pairing_code(device_owner)).json()
    second_answer = post_pair(client, create_pairing_code(device_owner)).json()

    assert first_answer["device_token"] != second_answer["device_token"]


@pytest.mark.spec("SR-60")
def test_eleventh_pair_attempt_from_one_address_within_ten_minutes_is_refused(client, db):
    with time_machine.travel(PAIRING_TIME, tick=False):
        attempt_statuses = [post_pair(client, "ABCDEFGH").status_code for _ in range(11)]

    assert attempt_statuses == [404] * 10 + [429]


@pytest.mark.spec("SR-60")
def test_pair_attempts_are_allowed_again_after_ten_minutes(client, db):
    with time_machine.travel(PAIRING_TIME, tick=False) as traveller:
        for _ in range(10):
            post_pair(client, "ABCDEFGH")
        traveller.shift(10 * 60 + 1)

        assert post_pair(client, "ABCDEFGH").status_code == 404
