import base64
import binascii
import json
import re
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from reporting.rejections import ReportRejection, invalid_field

UTC_TIMESTAMP_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z")
SUPPORTED_FORMAT_PATTERN = re.compile(r"report/1\.\d+")
ED25519_PUBLIC_KEY_BYTES = 32


def parse_utc_timestamp(timestamp_text: object) -> datetime:
    if not isinstance(timestamp_text, str) or not UTC_TIMESTAMP_PATTERN.fullmatch(timestamp_text):
        raise ValueError("time must be RFC 3339 UTC ending with Z")
    return datetime.fromisoformat(timestamp_text)


def check_report_format(report_format: str) -> str:
    if not SUPPORTED_FORMAT_PATTERN.fullmatch(report_format):
        raise ValueError("format must be report/1.<minor> on /api/report/v1/")
    return report_format


def decode_public_key(public_key_base64: object) -> bytes:
    try:
        public_key_bytes = base64.b64decode(str(public_key_base64), validate=True)
    except binascii.Error as decode_error:
        raise ValueError("public_key is not base64") from decode_error
    if len(public_key_bytes) != ED25519_PUBLIC_KEY_BYTES:
        raise ValueError("public_key must be 32 bytes")
    return public_key_bytes


UtcTimestamp = Annotated[datetime, BeforeValidator(parse_utc_timestamp)]
ReportFormat = Annotated[str, AfterValidator(check_report_format)]


class SoftwareVersion(BaseModel):
    version: str = Field(max_length=40)
    commit: str | None = Field(default=None, max_length=40)


class ClockStatus(BaseModel):
    is_ntp_synced: bool | None = None


class ReportEnvelope(BaseModel):
    model_config = ConfigDict(extra="ignore")

    format: ReportFormat
    sent_at: UtcTimestamp
    software: SoftwareVersion
    clock: ClockStatus | None = None


class DeviceReportEnvelope(ReportEnvelope):
    device_id: str = Field(max_length=20)


class PairRequest(ReportEnvelope):
    pairing_code: str = Field(max_length=20)
    public_key: Annotated[bytes, BeforeValidator(decode_public_key)]


def parse_json_object(body_bytes: bytes) -> dict:
    try:
        report_body = json.loads(body_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as decode_error:
        raise ReportRejection(400, "bad_json", "body is not valid UTF-8 JSON") from decode_error
    if not isinstance(report_body, dict):
        raise ReportRejection(400, "bad_json", "body must be a JSON object")
    return report_body


def validate_report_body[ReportModel: BaseModel](report_model: type[ReportModel], report_body: dict) -> ReportModel:
    try:
        return report_model.model_validate(report_body)
    except ValidationError as validation_error:
        first_error = validation_error.errors()[0]
        field_path = ".".join(str(location) for location in first_error["loc"])
        raise invalid_field(f"{field_path}: {first_error['msg']}") from validation_error
