from django.contrib.auth import logout
from django.http import HttpRequest
from django.views.decorators.csrf import ensure_csrf_cookie
from ninja import Router, Status
from ninja.decorators import decorate_view
from ninja.security import django_auth

from accounts.account_deletion import delete_account_with_all_data
from accounts.provider_apps import configured_provider_ids
from reporting.pairing import owner_display_name

account_router = Router(auth=django_auth, tags=["account"])
session_router = Router(tags=["account"])


@session_router.get("/session")
@decorate_view(ensure_csrf_cookie)
def show_session(request: HttpRequest) -> dict:
    sign_in_providers = configured_provider_ids()
    if not request.user.is_authenticated:
        return {"is_signed_in": False, "display_name": None, "providers": sign_in_providers}
    return {"is_signed_in": True, "display_name": owner_display_name(request.user), "providers": sign_in_providers}


@account_router.get("")
def show_account(request: HttpRequest) -> dict:
    return {
        "id": request.user.id,
        "display_name": owner_display_name(request.user),
        "providers": sorted(request.user.socialaccount_set.values_list("provider", flat=True)),
    }


@account_router.delete("", response={204: None})
def delete_account(request: HttpRequest):
    signed_in_account = request.user
    logout(request)
    delete_account_with_all_data(signed_in_account)
    return Status(204, None)
