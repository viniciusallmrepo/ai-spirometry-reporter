"""Tests for main application endpoints."""

from fastapi.testclient import TestClient


def test_health_check(client: TestClient) -> None:
    """Test health check endpoint returns OK status."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root_endpoint(client: TestClient) -> None:
    """Test root endpoint returns application information."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "name" in data
    assert "version" in data
    assert "guidelines" in data
    assert "reference_equations" in data
    assert data["name"] == "AI Spirometry Reporter"
    assert data["version"] == "0.1.0"
    assert data["guidelines"] == "ATS/ERS 2022"
    assert data["reference_equations"] == "GLI-2012"
