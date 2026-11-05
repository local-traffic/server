from django.urls import path

from reporting.device_reports import receive_unpair
from reporting.pairing import receive_pair_request

urlpatterns = [
    path("pair", receive_pair_request),
    path("unpair", receive_unpair),
]
