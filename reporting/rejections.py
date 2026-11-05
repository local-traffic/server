from django.http import JsonResponse


class ReportRejection(Exception):
    def __init__(self, http_status: int, error_code: str, message: str):
        super().__init__(message)
        self.http_status = http_status
        self.error_code = error_code
        self.message = message

    def as_response(self) -> JsonResponse:
        return JsonResponse({"error": self.error_code, "message": self.message}, status=self.http_status)


def invalid_field(message: str) -> ReportRejection:
    return ReportRejection(400, "invalid_field", message)


def bad_signature() -> ReportRejection:
    return ReportRejection(401, "bad_signature", "signature missing or not valid for this device")
