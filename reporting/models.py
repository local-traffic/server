from django.db import models

from devices.models import Device


class ReportRequest(models.Model):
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
