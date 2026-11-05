import pytest
from django.contrib.auth.models import User
from django.test import Client


@pytest.fixture
def owner_client(device_owner) -> Client:
    signed_in_client = Client()
    signed_in_client.force_login(device_owner)
    return signed_in_client


@pytest.fixture
def stranger_client(db) -> Client:
    stranger = User.objects.create_user(username="stranger")
    signed_in_client = Client()
    signed_in_client.force_login(stranger)
    return signed_in_client


@pytest.fixture
def staff_client(db) -> Client:
    operator = User.objects.create_user(username="operator", is_staff=True)
    signed_in_client = Client()
    signed_in_client.force_login(operator)
    return signed_in_client
