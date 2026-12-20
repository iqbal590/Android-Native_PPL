import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Isolate test database before importing app modules
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
TEST_DB_PATH = BACKEND_DIR / "test_iot.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["ADMIN_API_KEY"] = "test-admin-secret"
os.environ["GEMINI_API_KEY"] = ""

from datetime import datetime, timezone
from app.main import app  # noqa: E402
from app.ai_service import validate_ai_payload  # noqa: E402
from app.database import engine  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def _register_device(client: TestClient, device_id: str) -> str:
    resp = client.post(
        "/api/v1/devices/register",
        headers={"X-Admin-Key": "test-admin-secret"},
        json={
            "device_id": device_id,
            "device_name": f"Unit {device_id}",
            "vehicle_plate": "N 1234 AB",
            "firmware_version": "1.1.0",
        },
    )
    assert resp.status_code == 201
    return resp.json()["device_token"]


def test_health_endpoint(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_dashboard_html_and_overview(client: TestClient):
    page = client.get("/")
    assert page.status_code == 200
    assert "Smart Vehicle Security IoT" in page.text

    overview = client.get("/api/v1/dashboard/overview")
    assert overview.status_code == 200
    assert "summary" in overview.json()
    assert "devices" in overview.json()


def test_telemetry_auth_validation_and_idempotency(client: TestClient):
    token = _register_device(client, "esp32-motor-01")

    valid_payload = {
        "event_id": "evt-0001",
        "vibration_raw": 2450,
        "vibration_detected": True,
        "battery_mv": 3950,
        "rssi_dbm": -62,
        "latitude": -7.6469,
        "longitude": 112.9075,
        "engine_state": "MATI",
        "recorded_at": "2026-12-13T08:00:00Z",
    }

    # 1. Missing token -> 401
    r_unauth = client.post(
        "/api/v1/iot/telemetry",
        headers={"X-Device-Id": "esp32-motor-01"},
        json=valid_payload,
    )
    assert r_unauth.status_code == 401

    # 2. Unknown device -> 404
    r_unknown = client.post(
        "/api/v1/iot/telemetry",
        headers={"X-Device-Id": "esp32-unknown", "Authorization": f"Bearer {token}"},
        json=valid_payload,
    )
    assert r_unknown.status_code == 404

    # 3. Extreme invalid sensor bounds -> 422
    bad_payload = dict(valid_payload, event_id="evt-bad", vibration_raw=99999, latitude=200.0)
    r_invalid = client.post(
        "/api/v1/iot/telemetry",
        headers={"X-Device-Id": "esp32-motor-01", "Authorization": f"Bearer {token}"},
        json=bad_payload,
    )
    assert r_invalid.status_code == 422

    # 4. Valid first submission -> 201 Created + alert triggered (vibration while MATI)
    r_created = client.post(
        "/api/v1/iot/telemetry",
        headers={"X-Device-Id": "esp32-motor-01", "Authorization": f"Bearer {token}"},
        json=valid_payload,
    )
    assert r_created.status_code == 201
    body = r_created.json()
    assert body["duplicate"] is False
    assert body["alert_triggered"] is True

    # 5. Duplicate submission (same event_id) -> 200 OK idempotent
    r_dup = client.post(
        "/api/v1/iot/telemetry",
        headers={"X-Device-Id": "esp32-motor-01", "Authorization": f"Bearer {token}"},
        json=valid_payload,
    )
    assert r_dup.status_code == 200
    assert r_dup.json()["duplicate"] is True


def test_revoked_device_token_returns_403(client: TestClient):
    token = _register_device(client, "esp32-motor-02")

    revoke_resp = client.post(
        "/api/v1/devices/esp32-motor-02/revoke",
        headers={"X-Admin-Key": "test-admin-secret"},
    )
    assert revoke_resp.status_code == 200

    telemetry_resp = client.post(
        "/api/v1/iot/telemetry",
        headers={"X-Device-Id": "esp32-motor-02", "Authorization": f"Bearer {token}"},
        json={
            "event_id": "evt-revoked-01",
            "vibration_raw": 100,
            "vibration_detected": False,
            "battery_mv": 4000,
            "rssi_dbm": -55,
            "latitude": -7.6469,
            "longitude": 112.9075,
            "engine_state": "NYALA",
            "recorded_at": "2026-12-13T08:05:00Z",
        },
    )
    assert telemetry_resp.status_code == 403


def test_replay_nonce_blocked_and_ai_human_in_the_loop(client: TestClient):
    token = _register_device(client, "esp32-motor-03")

    # Log valid MQTT command execution
    cmd_ok = client.post(
        "/api/v1/iot/commands/log",
        headers={"X-Device-Id": "esp32-motor-03", "Authorization": f"Bearer {token}"},
        json={
            "device_id": "esp32-motor-03",
            "command": "ENGINE_KILL",
            "nonce": "nonce-abc-12345",
            "hmac_valid": True,
            "status": "EXECUTED",
        },
    )
    assert cmd_ok.status_code == 201

    # Replay same nonce -> 409 Conflict REPLAY_BLOCKED
    cmd_replay = client.post(
        "/api/v1/iot/commands/log",
        headers={"X-Device-Id": "esp32-motor-03", "Authorization": f"Bearer {token}"},
        json={
            "device_id": "esp32-motor-03",
            "command": "ENGINE_KILL",
            "nonce": "nonce-abc-12345",
            "hmac_valid": True,
            "status": "EXECUTED",
        },
    )
    assert cmd_replay.status_code == 409

    now_iso = datetime.now(timezone.utc).isoformat()
    # Send batch of 3 strong vibrations while engine MATI
    batch_resp = client.post(
        "/api/v1/iot/telemetry/batch",
        headers={"X-Device-Id": "esp32-motor-03", "Authorization": f"Bearer {token}"},
        json={
            "items": [
                {
                    "event_id": f"evt-batch-{i}",
                    "vibration_raw": 2900 + i * 50,
                    "vibration_detected": True,
                    "battery_mv": 3900,
                    "rssi_dbm": -65,
                    "latitude": -7.6469,
                    "longitude": 112.9075,
                    "engine_state": "MATI",
                    "recorded_at": now_iso,
                }
                for i in range(3)
            ]
        },
    )
    assert batch_resp.status_code == 201
    assert batch_resp.json()["inserted"] == 3
    assert batch_resp.json()["alerts_triggered"] == 3

    # Request AI anomaly analysis via intermediary endpoint
    ai_resp = client.post(
        "/api/v1/ai/analyze-sensor",
        json={"device_id": "esp32-motor-03", "window_minutes": 15},
    )
    assert ai_resp.status_code == 200
    ai_body = ai_resp.json()
    assert ai_body["risk_level"] == "CRITICAL"
    assert ai_body["anomaly_detected"] is True
    assert ai_body["requires_human_confirmation"] is True
    assert ai_body["human_decision"] == "PENDING"

    # Human-in-the-loop confirmation
    confirm_resp = client.post(
        f"/api/v1/ai/decisions/{ai_body['analysis_id']}/confirm",
        json={"decision": "APPROVED_ENGINE_KILL", "note": "Pemilik konfirmasi matikan mesin"},
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["human_decision"] == "APPROVED_ENGINE_KILL"


def test_ai_output_validator_rejects_out_of_bounds():
    with pytest.raises(ValueError):
        validate_ai_payload(
            {
                "risk_level": "UNKNOWN",
                "anomaly_detected": True,
                "explanation": "Test",
                "recommended_action": "MONITOR",
                "confidence": 0.5,
            }
        )
    with pytest.raises(ValueError):
        validate_ai_payload(
            {
                "risk_level": "HIGH",
                "anomaly_detected": True,
                "explanation": "Test",
                "recommended_action": "SOUND_ALARM",
                "confidence": 1.8,
            }
        )
