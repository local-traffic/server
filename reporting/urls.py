from django.urls import path

from reporting.pairing import receive_pair_request
from reporting.signed_endpoints import signed_json_endpoint
from reporting.unpairing import receive_unpair
from reporting.zone_sets import receive_zone_set

urlpatterns = [
    path("pair", receive_pair_request),
    path("unpair", signed_json_endpoint("unpair")(receive_unpair)),
    path("zones", signed_json_endpoint("zones")(receive_zone_set)),
]
