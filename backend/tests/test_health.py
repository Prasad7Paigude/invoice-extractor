"""Application-level tests."""

from __future__ import annotations


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "app" in body
    assert "version" in body


def test_health_response_has_no_secret_fields(client):
    body = client.get("/api/health").json()
    assert set(body) == {"status", "app", "version"}
    assert "key" not in str(body).lower()


def test_unknown_route_returns_404(client):
    response = client.get("/api/this-route-does-not-exist")
    assert response.status_code == 404
