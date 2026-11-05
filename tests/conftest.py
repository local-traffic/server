import pytest
from django.contrib.auth.models import User

from devices.models import Device
from tests.device_signing import SimulatedDeviceKey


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
