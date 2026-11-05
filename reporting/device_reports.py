from devices.models import Device
from reporting.models import ReportRequest
from reporting.signed_endpoints import signed_json_endpoint


@signed_json_endpoint("unpair")
def receive_unpair(device: Device, unpair_body: dict, report_request: ReportRequest) -> dict:
    device.unpair_by_device()
    return {"device_status": device.status}
