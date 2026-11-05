from ninja import NinjaAPI

from accounts.account_api import account_router, session_router
from api.api_errors import register_api_error_handlers
from devices.owner_api import owner_router
from local_views.view_api import owner_view_router, public_view_router
from measurements.public_api import public_router

website_api = NinjaAPI(urls_namespace="website_api", version="1")
register_api_error_handlers(website_api)
website_api.add_router("/me", account_router)
website_api.add_router("", session_router)
website_api.add_router("/me", owner_router)
website_api.add_router("", public_router)
website_api.add_router("/me", owner_view_router)
website_api.add_router("", public_view_router)


@website_api.get("/health")
def report_health(request) -> dict[str, str]:
    return {"status": "ok"}
