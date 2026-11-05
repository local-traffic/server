from django.db import transaction

from devices.models import Device


@transaction.atomic
def delete_account_with_all_data(account) -> None:
    for owned_device in Device.objects.filter(owner=account):
        owned_device.delete_with_all_data()
    account.delete()
