from django.contrib import admin

from reporting.models import ReportRequest, ZoneSet, ZoneSetActivation


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, shown_row=None) -> bool:
        return False


@admin.register(ReportRequest)
class ReportRequestAdmin(ReadOnlyAdmin):
    list_display = ["received_at", "device", "endpoint", "response_status", "report_format", "clock_offset_ms"]
    list_filter = ["endpoint", "response_status"]
    exclude = ["raw_body"]
    readonly_fields = ["raw_body_text"]

    @admin.display(description="raw body")
    def raw_body_text(self, report_request: ReportRequest) -> str:
        return bytes(report_request.raw_body).decode("utf-8", errors="replace")


@admin.register(ZoneSet)
class ZoneSetAdmin(ReadOnlyAdmin):
    list_display = ["device", "zone_set_hash"]


@admin.register(ZoneSetActivation)
class ZoneSetActivationAdmin(ReadOnlyAdmin):
    list_display = ["zone_set", "active_from", "received_at"]
