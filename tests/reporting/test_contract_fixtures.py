import json
from pathlib import Path

import pytest
import time_machine

from devices.pairing_codes import create_pairing_code
from tests.device_signing import post_signed_body

CONTRACT_DIR = Path(__file__).resolve().parent.parent / "contract"


def load_contract_body(contract_name: str, **placeholder_values) -> bytes:
    contract_text = (CONTRACT_DIR / f"{contract_name}.json").read_text()
    for placeholder, value in placeholder_values.items():
        contract_text = contract_text.replace(f"<{placeholder}>", value)
    return contract_text.encode()


@pytest.mark.spec("DEV-CONTRACT-1")
def test_contract_bodies_are_accepted_in_order(client, device_owner, device_key):
    with time_machine.travel("2026-11-05T14:31:08Z", tick=False):
        pair_body = load_contract_body(
            "pair", pairing_code=create_pairing_code(device_owner), public_key=device_key.public_key_base64
        )
        pair_response = post_signed_body(client, "pair", pair_body, device_key, None)
        device_id = pair_response.json()["device_id"]
        zones_response = post_signed_body(
            client, "zones", load_contract_body("zones", device_id=device_id), device_key, device_id
        )
        buckets_response = post_signed_body(
            client, "buckets", load_contract_body("buckets", device_id=device_id), device_key, device_id
        )

    assert (pair_response.status_code, zones_response.status_code, buckets_response.status_code) == (200, 200, 200)
    assert json.loads(buckets_response.content)["accepted"] == 2
