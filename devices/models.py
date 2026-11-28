import secrets

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from devices.snapshot_files import delete_scene_snapshot


def generate_device_id() -> str:
    return f"dev_{secrets.token_hex(8)}"


class DeviceQuerySet(models.QuerySet):
    def create_paired(self, owner, name: str, token_hash: str) -> "Device":
        return self.create(owner=owner, name=name, token_hash=token_hash, paired_at=timezone.now())


class Device(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active"
        UNPAIRED_BY_DEVICE = "unpaired_by_device"
        BLOCKED = "blocked"

    class Badge(models.TextChoices):
        NEW = "new"
        VERIFIED = "verified"
        FLAGGED = "flagged"

    id = models.CharField(primary_key=True, max_length=20, default=generate_device_id, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="devices")
    name = models.CharField(max_length=100)
    token_hash = models.CharField(max_length=64, unique=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    is_public = models.BooleanField(default=False)
    badge = models.CharField(max_length=10, choices=Badge.choices, default=Badge.NEW)
    created_at = models.DateTimeField(auto_now_add=True)
    paired_at = models.DateTimeField(null=True)
    last_report_at = models.DateTimeField(null=True)
    software_version = models.CharField(max_length=40, blank=True)

    objects = DeviceQuerySet.as_manager()

    def __str__(self) -> str:
        return f"{self.name} ({self.id})"

    def revoke_key(self, reason: str) -> None:
        if self.token_hash:
            RevokedDeviceKey.objects.update_or_create(
                token_hash=self.token_hash, defaults={"device_id": self.id, "reason": reason}
            )

    @transaction.atomic
    def unpair_by_device(self) -> None:
        self.revoke_key(RevokedDeviceKey.Reason.UNPAIRED)
        self.status = self.Status.UNPAIRED_BY_DEVICE
        self.save(update_fields=["status"])

    @transaction.atomic
    def block(self) -> None:
        self.revoke_key(RevokedDeviceKey.Reason.BLOCKED)
        self.status = self.Status.BLOCKED
        self.save(update_fields=["status"])

    @transaction.atomic
    def unblock(self) -> None:
        RevokedDeviceKey.objects.filter(token_hash=self.token_hash, reason=RevokedDeviceKey.Reason.BLOCKED).delete()
        self.status = self.Status.ACTIVE
        self.save(update_fields=["status"])

    @transaction.atomic
    def replace_key(self, new_token_hash: str) -> None:
        self.revoke_key(RevokedDeviceKey.Reason.REPLACED)
        self.token_hash = new_token_hash
        self.status = self.Status.ACTIVE
        self.paired_at = timezone.now()
        self.save(update_fields=["token_hash", "status", "paired_at"])
        self.counting_points.update(needs_check=True)

    @transaction.atomic
    def delete_with_all_data(self) -> None:
        self.revoke_key(RevokedDeviceKey.Reason.DELETED)
        delete_scene_snapshot(self.id)
        self.delete()


class RevokedDeviceKey(models.Model):
    class Reason(models.TextChoices):
        UNPAIRED = "unpaired"
        BLOCKED = "blocked"
        REPLACED = "replaced"
        DELETED = "deleted"

    device_id = models.CharField(max_length=20, db_index=True)
    token_hash = models.CharField(max_length=64, unique=True, null=True)
    revoked_at = models.DateTimeField(auto_now=True)
    reason = models.CharField(max_length=10, choices=Reason.choices)


class PairingCode(models.Model):
    code_hash = models.CharField(max_length=64, unique=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pairing_codes")
    device_name = models.CharField(max_length=100, blank=True)
    target_device = models.ForeignKey(Device, null=True, on_delete=models.CASCADE, related_name="pairing_codes")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)
    paired_device = models.ForeignKey(Device, null=True, on_delete=models.SET_NULL, related_name="+")


class PairAttempt(models.Model):
    client_address = models.GenericIPAddressField()
    attempted_at = models.DateTimeField(db_index=True)


class CountingPoint(models.Model):
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="counting_points")
    name = models.CharField(max_length=100)
    lat = models.FloatField(null=True)
    lon = models.FloatField(null=True)
    in_bearing_deg = models.FloatField(null=True)
    in_label = models.CharField(max_length=60, blank=True)
    out_label = models.CharField(max_length=60, blank=True)
    needs_check = models.BooleanField(default=False)
    ended_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return self.name


class Zone(models.Model):
    class Type(models.TextChoices):
        LINE = "line"
        POLYGON = "polygon"

    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="zones")
    counting_point = models.ForeignKey(CountingPoint, on_delete=models.CASCADE, related_name="zones")
    name = models.CharField(max_length=100)
    type = models.CharField(max_length=10, choices=Type.choices)
    active_from = models.DateTimeField()
    ended_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [models.Index(fields=["device", "name"])]

    def __str__(self) -> str:
        return self.name


class ZoneChange(models.Model):
    class Kind(models.TextChoices):
        MOVED = "moved"
        MOVED_A_LOT = "moved_a_lot"
        FLIPPED = "flipped"
        CLASSES = "classes"
        FRAME = "frame"

    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name="changes")
    zone_set_activation = models.ForeignKey(
        "reporting.ZoneSetActivation", on_delete=models.CASCADE, related_name="zone_changes"
    )
    kind = models.CharField(max_length=12, choices=Kind.choices)
    detail = models.JSONField()
