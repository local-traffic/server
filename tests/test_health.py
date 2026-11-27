import pytest


@pytest.mark.spec("SR-92")
def test_health_answers_ok(client):
    health_response = client.get("/api/v1/health")

    assert health_response.status_code == 200
    assert health_response.json() == {"status": "ok"}
