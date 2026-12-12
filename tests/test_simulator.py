"""End-to-end API tests for VCPD AI Dispatch."""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_and_initial_state() -> None:
    """Verify health endpoint and clean 0-star initial state."""
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    reset = client.post("/api/reset")
    assert reset.status_code == 200
    state = reset.json()
    assert state["wanted_level"] == 0
    assert len(state["zones"]) == 5


def test_action_escalation_mission_and_cooldown() -> None:
    """Verify action escalation, AI reasoning, mission resolution, and cooldown."""
    client.post("/api/reset")
    resp = client.post(
        "/api/action",
        json={"action": "Rob the Neon Vault Bank with an armed crew", "zone_id": "downtown"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["wanted_level"] >= 1
    assert len(data["incidents"]) == 1
    assert data["incidents"][0]["ai_reasoning"]
    assert data["active_mission"] is not None
    assert len(data["active_mission"]["choices"]) == 2

    resolved = client.post("/api/mission/resolve", json={"choice_index": 1})
    assert resolved.status_code == 200
    assert resolved.json()["active_mission"]["status"] in ("Completed", "Failed")

    cool = client.post("/api/cooldown")
    assert cool.status_code == 200
