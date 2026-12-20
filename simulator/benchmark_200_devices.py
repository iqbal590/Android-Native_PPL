"""Reproducible benchmark comparing naive IoT polling vs optimized Send-on-Change + Batching.

Runs against the real FastAPI app (in-process ASGI transport) with 5 devices and 200 devices
over a simulated 60-second window so numbers for Soal 2 & Soal 6 are genuinely measured.
"""

import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import statistics
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
SIM_DIR = ROOT / "simulator"
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(SIM_DIR))

BENCH_DB = BACKEND_DIR / "bench_iot.db"
if BENCH_DB.exists():
    BENCH_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{BENCH_DB.as_posix()}"
os.environ["ADMIN_API_KEY"] = "bench-admin"
os.environ["RATE_LIMIT_MAX_REQUESTS"] = "100000"

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import rate_limiter  # noqa: E402
from sensor_logic import TelemetryBatchBuffer, should_transmit_reading  # noqa: E402

rate_limiter.max_requests = 100000


async def register_devices(client: httpx.AsyncClient, count: int, prefix: str) -> list[tuple[str, str]]:
    creds: list[tuple[str, str]] = []
    for i in range(count):
        dev_id = f"{prefix}-dev-{i:03d}"
        r = await client.post(
            "/api/v1/devices/register",
            headers={"X-Admin-Key": "bench-admin"},
            json={"device_id": dev_id, "device_name": f"Motor {i}", "vehicle_plate": f"N {1000+i} XX"},
        )
        assert r.status_code == 201
        creds.append((dev_id, r.json()["device_token"]))
    return creds


def generate_60s_profile() -> list[int]:
    """60 seconds of SW-420 readings: mostly idle (170-210) with 1 brief bump at t=25s."""
    readings = [180 + (t % 30) for t in range(60)]
    readings[25] = 2150
    readings[26] = 1950
    return readings


async def run_scenario(client: httpx.AsyncClient, creds: list[tuple[str, str]], optimized: bool) -> dict:
    profile = generate_60s_profile()
    total_requests = 0
    total_payload_bytes = 0
    latencies_ms: list[float] = []
    now_iso = datetime.now(timezone.utc).isoformat()

    for dev_id, token in creds:
        headers = {"X-Device-Id": dev_id, "Authorization": f"Bearer {token}"}
        if not optimized:
            # Before optimization: transmit every 1 second individually (60 HTTP POSTs/min/device)
            for t, vibe in enumerate(profile):
                body = {
                    "event_id": f"naive-{dev_id}-{t}-{time.perf_counter_ns()}",
                    "vibration_raw": vibe,
                    "vibration_detected": vibe >= 1800,
                    "battery_mv": 3950,
                    "rssi_dbm": -64,
                    "latitude": -7.6469,
                    "longitude": 112.9075,
                    "engine_state": "MATI",
                    "recorded_at": now_iso,
                }
                total_payload_bytes += len(json.dumps(body).encode("utf-8"))
                t0 = time.perf_counter()
                resp = await client.post("/api/v1/iot/telemetry", headers=headers, json=body)
                latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                assert resp.status_code == 201
                total_requests += 1
        else:
            # After optimization: Send-on-Change + 30s heartbeat + batching (up to 10 items/POST)
            buf = TelemetryBatchBuffer(max_capacity=50, batch_size=10)
            last_vibe = None
            last_state = None
            last_tx_t = 0
            for t, vibe in enumerate(profile):
                if should_transmit_reading(vibe, last_vibe, "MATI", last_state, elapsed_seconds=float(t - last_tx_t)):
                    last_vibe = vibe
                    last_state = "MATI"
                    last_tx_t = t
                    buf.push(
                        {
                            "event_id": f"opt-{dev_id}-{t}-{time.perf_counter_ns()}",
                            "vibration_raw": vibe,
                            "vibration_detected": vibe >= 1800,
                            "battery_mv": 3950,
                            "rssi_dbm": -64,
                            "latitude": -7.6469,
                            "longitude": 112.9075,
                            "engine_state": "MATI",
                            "recorded_at": now_iso,
                        }
                    )
            while len(buf) > 0:
                batch_body = {"items": buf.pop_batch()}
                total_payload_bytes += len(json.dumps(batch_body).encode("utf-8"))
                t0 = time.perf_counter()
                resp = await client.post("/api/v1/iot/telemetry/batch", headers=headers, json=batch_body)
                latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                assert resp.status_code == 201
                total_requests += 1

    # Estimate ESP32 WiFi/GSM active TX power: ~180 mA @ 3.3V (~594 mW) for ~120ms per HTTP TX + 45 mA idle
    tx_seconds = total_requests * 0.12
    estimated_energy_mwh = (tx_seconds / 3600.0) * 594.0
    return {
        "devices": len(creds),
        "mode": "OPTIMIZED (Send-on-Change + Batch)" if optimized else "BEFORE (1s Naive Polling)",
        "http_requests": total_requests,
        "payload_kb": round(total_payload_bytes / 1024.0, 2),
        "avg_latency_ms": round(statistics.mean(latencies_ms), 2),
        "p95_latency_ms": round(sorted(latencies_ms)[int(0.95 * (len(latencies_ms) - 1))], 2),
        "est_tx_energy_mwh": round(estimated_energy_mwh, 3),
    }


async def main() -> None:
    Base.metadata.create_all(bind=engine)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        creds_5 = await register_devices(client, 5, "s5")
        creds_200 = await register_devices(client, 200, "s200")

        results = [
            await run_scenario(client, creds_5, optimized=False),
            await run_scenario(client, creds_5, optimized=True),
            await run_scenario(client, creds_200, optimized=False),
            await run_scenario(client, creds_200, optimized=True),
        ]

    print(json.dumps(results, indent=2))
    engine.dispose()
    if BENCH_DB.exists():
        BENCH_DB.unlink()


if __name__ == "__main__":
    asyncio.run(main())
