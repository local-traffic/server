from django.contrib import admin

from measurements.models import CountBucket, CountBucketConflict
from reporting.admin import ReadOnlyAdmin


@admin.register(CountBucket)
class CountBucketAdmin(ReadOnlyAdmin):
    list_display = ["start", "device", "zone_name", "observed_s", "counts"]
    list_filter = ["device"]
    date_hierarchy = "start"


@admin.register(CountBucketConflict)
class CountBucketConflictAdmin(ReadOnlyAdmin):
    list_display = ["start", "device", "zone_name", "observed_s", "counts"]
