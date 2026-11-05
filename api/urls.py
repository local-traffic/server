from django.contrib import admin
from django.urls import include, path

from api.website_api import website_api

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", website_api.urls),
    path("api/report/v1/", include("reporting.urls")),
    path("accounts/", include("allauth.urls")),
    path("_allauth/", include("allauth.headless.urls")),
]
