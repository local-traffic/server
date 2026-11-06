import pytest
from django.contrib.auth.models import User

from devices.models import Device
from tests.device_signing import SimulatedDeviceKey


@pytest.fixture(autouse=True)
def sign_in_providers_without_credentials(settings):
    """Tests never see the developer's real OAuth keys from .env; tests that need providers set their own."""
    settings.SOCIALACCOUNT_PROVIDERS = {
        provider_id: provider_settings | {"APP": {"client_id": "", "secret": ""}}
        for provider_id, provider_settings in settings.SOCIALACCOUNT_PROVIDERS.items()
    }


@pytest.fixture
def device_owner(db) -> User:
    return User.objects.create_user(username="jana", first_name="Jana", last_name="Nováková")


@pytest.fixture
def device_key() -> SimulatedDeviceKey:
    return SimulatedDeviceKey()


@pytest.fixture
def paired_device(device_owner, device_key) -> Device:
    return Device.objects.create_paired(
        owner=device_owner, name="Kodaňská window", public_key=device_key.public_key_bytes
    )
