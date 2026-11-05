import base64
import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

REPORT_FORMAT = "report/1.0"


class SimulatedDeviceKey:
    def __init__(self):
        self.private_key = Ed25519PrivateKey.generate()

    @property
    def public_key_bytes(self) -> bytes:
        return self.private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)

    @property
    def public_key_base64(self) -> str:
        return base64.b64encode(self.public_key_bytes).decode()

    def sign_base64(self, signed_message: bytes) -> str:
        return base64.b64encode(self.private_key.sign(signed_message)).decode()


def build_envelope(device_id: str | None, **extra_fields) -> dict:
    envelope = {
        "format": REPORT_FORMAT,
        "sent_at": "2026-11-05T14:35:07.412Z",
        "software": {"version": "0.1.0", "commit": "84f79ce"},
        "clock": {"is_ntp_synced": True},
    }
    if device_id is not None:
        envelope["device_id"] = device_id
    return envelope | extra_fields


def post_signed_body(client, endpoint: str, body_bytes: bytes, device_key: SimulatedDeviceKey, device_id: str | None):
    signed_headers = {"X-Signature": device_key.sign_base64(body_bytes)}
    if device_id is not None:
        signed_headers["X-Device-Id"] = device_id
    return client.post(
        f"/api/report/v1/{endpoint}", data=body_bytes, content_type="application/json", headers=signed_headers
    )


def post_signed_json(client, endpoint: str, request_body: dict, device_key: SimulatedDeviceKey, device_id: str | None):
    return post_signed_body(client, endpoint, json.dumps(request_body).encode(), device_key, device_id)
