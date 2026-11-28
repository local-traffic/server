import json

from devices.device_tokens import generate_device_token, hash_device_token

REPORT_FORMAT = "report/1.0"


class SimulatedDeviceToken:
    def __init__(self, device_token: str | None = None):
        self.device_token = device_token or generate_device_token()

    @property
    def token_hash(self) -> str:
        return hash_device_token(self.device_token)

    @property
    def authorization_headers(self) -> dict:
        return {"Authorization": f"Bearer {self.device_token}"}


def build_envelope(**extra_fields) -> dict:
    envelope = {
        "format": REPORT_FORMAT,
        "sent_at": "2026-11-05T14:35:07.412Z",
        "software": {"version": "0.1.0", "commit": "84f79ce"},
        "clock": {"is_ntp_synced": True},
    }
    return envelope | extra_fields


def post_device_body(client, endpoint: str, body_bytes: bytes, device_token: SimulatedDeviceToken | None):
    return client.post(
        f"/api/report/v1/{endpoint}",
        data=body_bytes,
        content_type="application/json",
        headers=device_token.authorization_headers if device_token else {},
    )


def post_device_json(client, endpoint: str, request_body: dict, device_token: SimulatedDeviceToken | None):
    return post_device_body(client, endpoint, json.dumps(request_body).encode(), device_token)


TINY_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 60 + b"\xff\xd9"


def snapshot_headers(captured_at: str, zone_set_hash: str = "sha256:zones") -> dict:
    return {
        "X-Report-Format": REPORT_FORMAT,
        "X-Captured-At": captured_at,
        "X-Zone-Set-Hash": zone_set_hash,
        "X-Software-Version": "0.1.0",
    }


def post_snapshot(client, device_token: SimulatedDeviceToken, captured_at: str, jpeg_bytes=TINY_JPEG):
    return client.post(
        "/api/report/v1/snapshots",
        data=jpeg_bytes,
        content_type="image/jpeg",
        headers=snapshot_headers(captured_at) | device_token.authorization_headers,
    )
