r"""Menjalankan skenario nyata UAS (Soal 1, 4, 5, 6) terhadap server FastAPI yang sedang aktif.

Cara pakai:
  .\backend\.venv\Scripts\python.exe simulator/run_uas_demo_scenarios.py --base-url http://127.0.0.1:8000
"""

import argparse
from datetime import datetime, timezone
import os
import time

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="Live UAS Demo & Evidence Runner")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--admin-key", default=os.getenv("ADMIN_API_KEY", "change-this-admin-key"))
    parser.add_argument("--device-id", default="esp32-motor-01")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    now_iso = datetime.now(timezone.utc).isoformat()
    ts = int(time.time())

    with httpx.Client(base_url=base, timeout=10.0) as client:
        print("=== 1. HEALTH CHECK ===")
        r_health = client.get("/health")
        print(r_health.status_code, r_health.json())

        print("\n=== 2. REGISTRASI PERANGKAT & TOKEN ===")
        reg = client.post(
            "/api/v1/devices/register",
            headers={"X-Admin-Key": args.admin_key},
            json={
                "device_id": args.device_id,
                "device_name": "Motor Honda Beat Demo",
                "vehicle_plate": "N 2026 IQB",
                "firmware_version": "1.1.0",
            },
        )
        if reg.status_code == 201:
            token = reg.json()["device_token"]
            print(f"201 Created -> device_id={args.device_id}, token={token[:12]}... (disembunyikan)")
        else:
            print(f"Status {reg.status_code}: {reg.json()} (gunakan device baru untuk token baru)")
            alt_id = f"{args.device_id}-{ts}"
            reg2 = client.post(
                "/api/v1/devices/register",
                headers={"X-Admin-Key": args.admin_key},
                json={
                    "device_id": alt_id,
                    "device_name": "Motor Demo Live",
                    "vehicle_plate": "N 2026 IQB",
                    "firmware_version": "1.1.0",
                },
            )
            reg2.raise_for_status()
            args.device_id = alt_id
            token = reg2.json()["device_token"]
            print(f"201 Created -> device_id={args.device_id}, token={token[:12]}...")

        headers = {"X-Device-Id": args.device_id, "Authorization": f"Bearer {token}"}

        print("\n=== 3. SKENARIO PENGUJIAN HTTP API (SOAL 1 & 4) ===")
        evt_id = f"demo-evt-{ts}"
        normal_payload = {
            "event_id": evt_id,
            "vibration_raw": 210,
            "vibration_detected": False,
            "battery_mv": 3980,
            "rssi_dbm": -60,
            "latitude": -7.6469,
            "longitude": 112.9075,
            "engine_state": "MATI",
            "recorded_at": now_iso,
        }

        # Skenario Berhasil (201)
        r_ok = client.post("/api/v1/iot/telemetry", headers=headers, json=normal_payload)
        print(f"[S1 Normal]        HTTP {r_ok.status_code} -> {r_ok.json()}")

        # Skenario Duplikasi Data (200 Idempotent)
        r_dup = client.post("/api/v1/iot/telemetry", headers=headers, json=normal_payload)
        print(f"[S2 Duplikat]      HTTP {r_dup.status_code} -> {r_dup.json()}")

        # Skenario Akses Tanpa Token (401)
        r_401 = client.post("/api/v1/iot/telemetry", headers={"X-Device-Id": args.device_id}, json=normal_payload)
        print(f"[S3 Tanpa Token]   HTTP {r_401.status_code} -> {r_401.json()}")

        # Skenario Sensor Ekstrem (422)
        bad = dict(normal_payload, event_id=f"bad-{ts}", vibration_raw=99999, latitude=200.0)
        r_422 = client.post("/api/v1/iot/telemetry", headers=headers, json=bad)
        print(f"[S4 Sensor Ekstrem] HTTP {r_422.status_code} -> invalid payload rejected")

        # Skenario Perangkat Tidak Terdaftar (404)
        r_404 = client.post(
            "/api/v1/iot/telemetry",
            headers={"X-Device-Id": "esp32-hantu", "Authorization": f"Bearer {token}"},
            json=normal_payload,
        )
        print(f"[S5 Device 404]    HTTP {r_404.status_code} -> {r_404.json()}")

        # Skenario Replay Nonce Attack (409)
        nonce = f"nonce-{ts}"
        r_cmd1 = client.post(
            "/api/v1/iot/commands/log",
            headers=headers,
            json={"device_id": args.device_id, "command": "ENGINE_KILL", "nonce": nonce, "hmac_valid": True, "status": "EXECUTED"},
        )
        r_cmd2 = client.post(
            "/api/v1/iot/commands/log",
            headers=headers,
            json={"device_id": args.device_id, "command": "ENGINE_KILL", "nonce": nonce, "hmac_valid": True, "status": "EXECUTED"},
        )
        print(f"[S6 Replay Attack] HTTP {r_cmd1.status_code} lalu {r_cmd2.status_code} -> {r_cmd2.json()}")

        print("\n=== 4. KIRIM GETARAN ANOMALI SW-420 & ANALISIS AI (SOAL 5) ===")
        batch = {
            "items": [
                {
                    "event_id": f"vibe-{ts}-{i}",
                    "vibration_raw": 2700 + i * 120,
                    "vibration_detected": True,
                    "battery_mv": 3910,
                    "rssi_dbm": -64,
                    "latitude": -7.6469,
                    "longitude": 112.9075,
                    "engine_state": "MATI",
                    "recorded_at": now_iso,
                }
                for i in range(4)
            ]
        }
        r_batch = client.post("/api/v1/iot/telemetry/batch", headers=headers, json=batch)
        print(f"[Batch Anomali] HTTP {r_batch.status_code} -> {r_batch.json()}")

        r_ai = client.post("/api/v1/ai/analyze-sensor", json={"device_id": args.device_id, "window_minutes": 15})
        print(f"[AI Analysis]   HTTP {r_ai.status_code} -> {r_ai.json()}")

        print(f"\nSelesai! Buka Dashboard {base}/ dan masukkan Device ID '{args.device_id}' di aplikasi Android untuk sinkronisasi.")


if __name__ == "__main__":
    main()
