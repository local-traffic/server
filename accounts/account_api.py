from django.contrib.auth import logout
from django.http import HttpRequest
from ninja import Router, Status
from ninja.security import django_auth

from accounts.account_deletion import delete_account_with_all_data
from reporting.pairing import owner_display_name

account_router = Router(auth=django_auth, tags=["account"])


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
