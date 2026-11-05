from django.contrib import admin
from django.urls import include, path, re_path

from api.website_api import website_api
from api.website_files import serve_website

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", website_api.urls),
    path("api/report/v1/", include("reporting.urls")),
    path("accounts/", include("allauth.urls")),
    path("_allauth/", include("allauth.headless.urls")),
    re_path(r"^(?!api/|admin/|accounts/|_allauth/|media/|static/)(?P<page_path>.*)$", serve_website),
]
