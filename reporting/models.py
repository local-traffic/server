from django.db import models

from api.append_only import AppendOnlyModel
from devices.models import Device


class ReportRequest(AppendOnlyModel):
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="report_requests")
    endpoint = models.CharField(max_length=20)
    received_at = models.DateTimeField()
    raw_body = models.BinaryField()
    signature = models.CharField(max_length=100)
    clock_offset_ms = models.BigIntegerField(null=True)
    is_ntp_synced = models.BooleanField(null=True)
    report_format = models.CharField(max_length=20, blank=True)
    software_version = models.CharField(max_length=40, blank=True)
    response_status = models.PositiveSmallIntegerField()


class ZoneSet(models.Model):
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="zone_sets")
    zone_set_hash = models.CharField(max_length=80)
    frame = models.JSONField()
    zones = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["device", "zone_set_hash"], name="unique_zone_set_per_device")]


class ZoneSetActivation(models.Model):
    zone_set = models.ForeignKey(ZoneSet, on_delete=models.CASCADE, related_name="activations")
    active_from = models.DateTimeField()
    received_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["zone_set", "active_from"], name="unique_activation_per_zone_set")
        ]


class SceneSnapshot(models.Model):
    device = models.OneToOneField(Device, on_delete=models.CASCADE, related_name="scene_snapshot")
    captured_at = models.DateTimeField()
    zone_set_hash = models.CharField(max_length=80)
