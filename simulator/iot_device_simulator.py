"""Interactive Virtual ESP32 Vehicle Node Simulator (HTTP Telemetry + MQTT AES/HMAC Receiver).

Useful for live demo alongside Wokwi ESP32 Simulator:
  python simulator/iot_device_simulator.py --backend http://127.0.0.1:8000 --device-id esp32-motor-01 --token <TOKEN>
"""

import argparse
from datetime import datetime, timezone
import json
import os
import sys
import time
from pathlib import Path

import httpx
import paho.mqtt.client as mqtt

SIM_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SIM_DIR))
from sensor_logic import parse_and_validate_sensor, verify_and_decrypt_command  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Virtual ESP32 Smart Vehicle Simulator")
    parser.add_argument("--backend", default="http://127.0.0.1:8000")
    parser.add_argument("--device-id", default="esp32-motor-01")
    parser.add_argument("--token", default=os.getenv("DEVICE_TOKEN", ""))
    parser.add_argument("--broker", default="broker.hivemq.com")
    parser.add_argument("--topic-cmd", default="skripsi/iqbal/command")
    parser.add_argument("--topic-status", default="vehicle/telemetry/status")
    args = parser.parse_args()

    aes_key = os.getenv("AES_SECRET_KEY", "IqbalSkripsi128!").encode("utf-8")
    hmac_key = os.getenv("HMAC_SECRET_KEY", "IqbalHmacSecret256!").encode("utf-8")
    expected_pin = os.getenv("VEHICLE_PIN", "123456")
    seen_nonces: set[str] = set()
    state = {"engine": "NYALA"}

    def on_connect(client, _userdata, _flags, reason_code, _props=None):
        print(f"[MQTT] Connected ({reason_code}), subscribing to {args.topic_cmd} QoS=1")
        client.subscribe(args.topic_cmd, qos=1)

    def on_message(client, _userdata, msg):
        try:
            packet = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            print("[MQTT] Non-JSON or legacy payload ignored")
            return
        ok, status, data = verify_and_decrypt_command(packet, aes_key, hmac_key, seen_nonces)
        if not ok or data is None:
            print(f"[SEC] Command rejected: {status}")
            client.publish(args.topic_status, json.dumps({"device_id": args.device_id, "status": status}), qos=1)
            return
        if data.get("pin") != expected_pin:
            print("[SEC] INVALID_PIN")
            return
        cmd = data.get("command")
        if cmd == "ENGINE_KILL":
            state["engine"] = "MATI"
        elif cmd == "ENGINE_START":
            state["engine"] = "NYALA"
        print(f"[ACT] {cmd} executed -> engine={state['engine']}")
        client.publish(
            args.topic_status,
            json.dumps({"device_id": args.device_id, "engine_state": state["engine"], "status": "EXECUTED"}),
            qos=1,
        )

    mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    mqtt_client.on_connect = on_connect
    mqtt_client.on_message = on_message
    mqtt_client.connect(args.broker, 1883, keepalive=30)
    mqtt_client.loop_start()

    print(f"[SIM] Running virtual node '{args.device_id}' (Ctrl+C to stop)")
    try:
        seq = 0
        while True:
            seq += 1
            raw_vibe = 2650 if seq % 4 == 0 else 190
            reading = parse_and_validate_sensor(raw_vibe, 3950, -63)
            if reading.valid and args.token:
                payload = {
                    "event_id": f"sim-{args.device_id}-{int(time.time())}-{seq}",
                    "vibration_raw": reading.vibration_raw,
                    "vibration_detected": reading.vibration_detected,
                    "battery_mv": reading.battery_mv,
                    "rssi_dbm": reading.rssi_dbm,
                    "latitude": -7.6469,
                    "longitude": 112.9075,
                    "engine_state": state["engine"],
                    "recorded_at": datetime.now(timezone.utc).isoformat(),
                }
                try:
                    resp = httpx.post(
                        f"{args.backend}/api/v1/iot/telemetry",
                        headers={"X-Device-Id": args.device_id, "Authorization": f"Bearer {args.token}"},
                        json=payload,
                        timeout=5.0,
                    )
                    print(f"[HTTP] seq={seq} vibe={reading.vibration_raw} status={resp.status_code}")
                except Exception as exc:
                    print(f"[HTTP] Offline/Error: {exc}")
            time.sleep(5)
    except KeyboardInterrupt:
        mqtt_client.loop_stop()
        mqtt_client.disconnect()


if __name__ == "__main__":
    main()
