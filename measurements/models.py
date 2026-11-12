from django.db import models

from api.append_only import AppendOnlyModel
from devices.models import Device, Zone


class CountBucket(AppendOnlyModel):
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="count_buckets")
    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name="count_buckets")
    zone_name = models.CharField(max_length=100)
    start = models.DateTimeField()
    duration_s = models.PositiveIntegerField()
    observed_s = models.PositiveIntegerField()
    counts = models.JSONField()
    speed_histogram = models.JSONField(null=True)
    noise_histogram = models.JSONField(null=True)
    report_request = models.ForeignKey("reporting.ReportRequest", on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["device", "zone_name", "start"], name="unique_bucket_per_zone_window")
        ]
        indexes = [models.Index(fields=["zone", "start"])]


class CountBucketConflict(models.Model):
    """A resent bucket whose counts differ from the stored one; kept for the operator, never shown publicly."""

    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="count_bucket_conflicts")
    zone_name = models.CharField(max_length=100)
    start = models.DateTimeField()
    observed_s = models.PositiveIntegerField()
    counts = models.JSONField()
    speed_histogram = models.JSONField(null=True)
    noise_histogram = models.JSONField(null=True)
    report_request = models.ForeignKey("reporting.ReportRequest", on_delete=models.CASCADE, related_name="+")
