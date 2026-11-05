from django.contrib import admin

from local_views.models import LocalView


@admin.register(LocalView)
class LocalViewAdmin(admin.ModelAdmin):
    list_display = ["slug", "title", "owner", "created_at"]
