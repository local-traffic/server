from datetime import datetime, timedelta
from typing import Annotated, Literal

from django.db.models import Q
from pydantic import BaseModel, Field, StrictInt, model_validator

from devices.models import Device, Zone
from measurements.models import CountBucket, CountBucketConflict
from reporting.envelope import ReportEnvelope, UtcTimestamp, validate_report_body
from reporting.models import ReportRequest, ZoneSet
from reporting.rejections import ReportRejection, invalid_field
from reporting.zone_sets import ReportedZoneSet, activate_zone_set

BUCKET_DURATION_S = 300
MAX_BUCKETS_PER_REQUEST = 288
MAX_ZONE_SETS_PER_REQUEST = 50
MAX_FUTURE_START = timedelta(minutes=5)
COUNT_KEYS_BY_ZONE_TYPE = {"line": {"in", "out"}, "polygon": {"zone_enter", "zone_exit"}}
MAX_SPEED_BINS = 40
MAX_NOISE_BINS = 30

ClassName = Annotated[str, Field(min_length=1, max_length=32)]
CountKey = Literal["in", "out", "zone_enter", "zone_exit"]
VehicleNumber = Annotated[StrictInt, Field(ge=0)]
SpeedHistogram = dict[CountKey, dict[ClassName, Annotated[list[VehicleNumber], Field(max_length=MAX_SPEED_BINS)]]]
NoiseHistogram = dict[CountKey, dict[ClassName, Annotated[list[VehicleNumber], Field(max_length=MAX_NOISE_BINS)]]]


class CountBucketReport(BaseModel):
    zone_name: str = Field(min_length=1, max_length=100)
    zone_set_hash: str = Field(min_length=1, max_length=80)
    start: UtcTimestamp
    duration_s: Literal[300]
    observed_s: StrictInt = Field(ge=0, le=BUCKET_DURATION_S)
    counts: dict[CountKey, dict[ClassName, VehicleNumber]]
    speed_histogram: SpeedHistogram | None = None
    noise_histogram: NoiseHistogram | None = None

    @model_validator(mode="after")
    def check_start_alignment(self) -> "CountBucketReport":
        if self.start.timestamp() % BUCKET_DURATION_S != 0:
            raise ValueError("start must be aligned to 300 seconds")
        return self


class CountBucketsReport(ReportEnvelope):
    zone_sets: list[ReportedZoneSet] = Field(default_factory=list, max_length=MAX_ZONE_SETS_PER_REQUEST)
    buckets: list[CountBucketReport] = Field(default_factory=list)


def reject_too_many_buckets(buckets_body: dict) -> None:
    reported_buckets = buckets_body.get("buckets")
    if isinstance(reported_buckets, list) and len(reported_buckets) > MAX_BUCKETS_PER_REQUEST:
        raise ReportRejection(413, "too_many_buckets", f"at most {MAX_BUCKETS_PER_REQUEST} buckets per request")


def load_zone_sets(device: Device, bucket_reports: list[CountBucketReport]) -> dict[str, ZoneSet]:
    referenced_hashes = {bucket_report.zone_set_hash for bucket_report in bucket_reports}
    zone_sets_by_hash = {
        zone_set.zone_set_hash: zone_set
        for zone_set in ZoneSet.objects.filter(device=device, zone_set_hash__in=referenced_hashes)
    }
    if referenced_hashes - zone_sets_by_hash.keys():
        raise ReportRejection(409, "unknown_zone_set", "send the zone set in zone_sets with its buckets")
    return zone_sets_by_hash


def zone_type_in_set(zone_set: ZoneSet, zone_name: str) -> str:
    for zone_definition in zone_set.zones:
        if zone_definition["name"] == zone_name:
            return zone_definition["type"]
    raise invalid_field(f"zone {zone_name!r} is not in zone set {zone_set.zone_set_hash}")


def resolve_zone(device: Device, zone_name: str, window_start: datetime) -> Zone:
    window_end = window_start + timedelta(seconds=BUCKET_DURATION_S)
    overlapping_zone = (
        Zone.objects.filter(device=device, name=zone_name, active_from__lt=window_end)
        .filter(Q(ended_at=None) | Q(ended_at__gt=window_start))
        .order_by("-active_from")
        .first()
    )
    if overlapping_zone is None:
        raise invalid_field(f"zone {zone_name!r} did not exist in the window starting {window_start.isoformat()}")
    return overlapping_zone


def resolve_bucket_zone(device: Device, bucket_report: CountBucketReport, zone_set: ZoneSet, now: datetime) -> Zone:
    if bucket_report.start > now + MAX_FUTURE_START:
        raise invalid_field("start is in the future")
    zone_type = zone_type_in_set(zone_set, bucket_report.zone_name)
    for keyed_field in (bucket_report.counts, bucket_report.speed_histogram or {}, bucket_report.noise_histogram or {}):
        if keyed_field.keys() - COUNT_KEYS_BY_ZONE_TYPE[zone_type]:
            raise invalid_field(f"counts of a {zone_type} zone use only {sorted(COUNT_KEYS_BY_ZONE_TYPE[zone_type])}")
    return resolve_zone(device, bucket_report.zone_name, bucket_report.start)


def store_bucket(device: Device, zone: Zone, bucket_report: CountBucketReport, report_request: ReportRequest) -> str:
    stored_bucket = CountBucket.objects.filter(
        device=device, zone_name=bucket_report.zone_name, start=bucket_report.start
    ).first()
    reported_content = bucket_report.model_dump(include={"observed_s", "counts", "speed_histogram", "noise_histogram"})
    if stored_bucket is None:
        CountBucket.objects.create(
            device=device,
            zone=zone,
            zone_name=bucket_report.zone_name,
            start=bucket_report.start,
            duration_s=bucket_report.duration_s,
            report_request=report_request,
            **reported_content,
        )
        return "accepted"
    if {content_field: getattr(stored_bucket, content_field) for content_field in reported_content} == reported_content:
        return "duplicates"
    CountBucketConflict.objects.create(
        device=device,
        zone_name=bucket_report.zone_name,
        start=bucket_report.start,
        report_request=report_request,
        **reported_content,
    )
    return "conflicts"


def receive_buckets(device: Device, buckets_body: dict, report_request: ReportRequest) -> dict:
    reject_too_many_buckets(buckets_body)
    buckets_report = validate_report_body(CountBucketsReport, buckets_body)
    stored_zone_set_count = sum(
        activate_zone_set(device, reported_zone_set, report_request.received_at)
        for reported_zone_set in buckets_report.zone_sets
    )
    bucket_reports = buckets_report.buckets
    zone_sets_by_hash = load_zone_sets(device, bucket_reports)
    resolved_zones = [
        resolve_bucket_zone(
            device, bucket_report, zone_sets_by_hash[bucket_report.zone_set_hash], report_request.received_at
        )
        for bucket_report in bucket_reports
    ]
    bucket_outcome_counts = {"accepted": 0, "duplicates": 0, "conflicts": 0}
    for zone, bucket_report in zip(resolved_zones, bucket_reports, strict=True):
        bucket_outcome_counts[store_bucket(device, zone, bucket_report, report_request)] += 1
    return bucket_outcome_counts | {"zone_sets_stored": stored_zone_set_count}
