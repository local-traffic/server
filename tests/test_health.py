import pytest


@pytest.mark.spec("WEB-HEALTH-1")
def test_health_answers_ok(client):
    health_response = client.get("/api/v1/health")

    assert health_response.status_code == 200
    assert health_response.json() == {"status": "ok"}
