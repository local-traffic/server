from django.urls import path

from reporting.buckets import receive_buckets
from reporting.device_endpoints import device_json_endpoint
from reporting.pairing import receive_pair_request
from reporting.snapshots import receive_snapshot
from reporting.unpairing import receive_unpair

urlpatterns = [
    path("pair", receive_pair_request),
    path("unpair", device_json_endpoint("unpair")(receive_unpair)),
    path("buckets", device_json_endpoint("buckets")(receive_buckets)),
    path("snapshots", receive_snapshot),
]
