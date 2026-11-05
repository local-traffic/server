from django.http import HttpRequest
from ninja import NinjaAPI
from ninja.errors import AuthenticationError, ValidationError


class ApiError(Exception):
    def __init__(self, http_status: int, error_code: str, message: str):
        super().__init__(message)
        self.http_status = http_status
        self.error_code = error_code
        self.message = message


def not_found() -> ApiError:
    return ApiError(404, "not_found", "not found")


def describe_validation_error(validation_error: ValidationError) -> str:
    first_error = validation_error.errors[0]
    field_path = ".".join(
        str(location) for location in first_error.get("loc", ()) if location not in ("body", "payload")
    )
    return f"{field_path}: {first_error.get('msg', 'invalid')}"


def register_api_error_handlers(website_api: NinjaAPI) -> None:
    @website_api.exception_handler(ApiError)
    def answer_api_error(request: HttpRequest, api_error: ApiError):
        return website_api.create_response(
            request, {"error": api_error.error_code, "message": api_error.message}, status=api_error.http_status
        )

    @website_api.exception_handler(AuthenticationError)
    def answer_not_signed_in(request: HttpRequest, authentication_error: AuthenticationError):
        return website_api.create_response(request, {"error": "not_signed_in", "message": "sign in first"}, status=401)

    @website_api.exception_handler(ValidationError)
    def answer_invalid_field(request: HttpRequest, validation_error: ValidationError):
        return website_api.create_response(
            request, {"error": "invalid_field", "message": describe_validation_error(validation_error)}, status=422
        )
