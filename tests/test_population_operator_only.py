"""Issue #21 (part 2): only the operator regenerates the shared population."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import main
from backend import invites, population


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("AVATAR_INVITE_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("APP_ACCESS_TOKEN", raising=False)
    monkeypatch.setattr(main, "bind_host", "127.0.0.1")
    monkeypatch.setattr(main, "bind_port", 8000)
    monkeypatch.setattr(population, "POPULATION_FILE", tmp_path / "population.json")
    monkeypatch.setattr(main.audit, "AUDIT_FILE", tmp_path / "audit.jsonl")
    monkeypatch.setattr(main.config, "POPULATION_SIZE", 10)
    main.reset_rate_limits()
    invites.close_store()
    yield
    invites.close_store()


def _tester(monkeypatch) -> TestClient:
    monkeypatch.setenv("AVATAR_INVITE_MODE", "1")
    issued = invites.create_invite(label="ada")
    client = TestClient(main.app, base_url="http://127.0.0.1:8000")
    assert client.get("/", params={"token": issued.token}, follow_redirects=False).status_code == 303
    return client


def test_tester_cannot_regenerate_and_population_is_unchanged(env, monkeypatch):
    before = population.load_population()
    client = _tester(monkeypatch)

    response = client.post("/api/population/regenerate", json={"size": 3})

    assert response.status_code == 403
    assert "Only the operator" in response.json()["detail"]
    assert population.load_population() == before


def test_tester_page_is_told_regenerating_is_off(env, monkeypatch):
    client = _tester(monkeypatch)
    assert client.get("/api/population").json()["regenerate_allowed"] is False


def test_operator_in_local_mode_can_regenerate(env, monkeypatch):
    monkeypatch.delenv("AVATAR_INVITE_MODE", raising=False)
    client = TestClient(main.app, base_url="http://127.0.0.1:8000")

    assert client.get("/api/population").json()["regenerate_allowed"] is True
    response = client.post("/api/population/regenerate", json={"size": 3})
    assert response.status_code == 200 and response.json()["size"] == 3
