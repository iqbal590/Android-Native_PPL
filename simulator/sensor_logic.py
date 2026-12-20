"""IoT sensor parsing, send-on-change filtering, batching, and AES-128-CBC + HMAC helpers."""

from collections import deque
import base64
from dataclasses import dataclass
import hashlib
import hmac
import json
import math
import os
from typing import Any, Optional

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


@dataclass
class SensorReading:
    vibration_raw: int
    vibration_detected: bool
    battery_mv: int
    rssi_dbm: int
    valid: bool
    reason: str = "ok"


def parse_and_validate_sensor(
    raw_adc: Any,
    battery_mv: Any,
    rssi_dbm: Any,
    vibe_alarm_threshold: int = 1800,
) -> SensorReading:
    """Validate raw ESP32 SW-420 & power readings against empty/NaN/extreme values."""
    if raw_adc is None or battery_mv is None or rssi_dbm is None:
        return SensorReading(0, False, 0, -120, valid=False, reason="empty_sensor_value")

    try:
        vibe_f = float(raw_adc)
        batt_f = float(battery_mv)
        rssi_f = float(rssi_dbm)
    except (TypeError, ValueError):
        return SensorReading(0, False, 0, -120, valid=False, reason="non_numeric_sensor_value")

    if not (math.isfinite(vibe_f) and math.isfinite(batt_f) and math.isfinite(rssi_f)):
        return SensorReading(0, False, 0, -120, valid=False, reason="non_finite_sensor_value")

    vibe = int(vibe_f)
    batt = int(batt_f)
    rssi = int(rssi_f)

    if vibe < 0 or vibe > 4095:
        return SensorReading(vibe, False, batt, rssi, valid=False, reason="vibration_out_of_adc_range")
    if batt < 0 or batt > 20000:
        return SensorReading(vibe, False, batt, rssi, valid=False, reason="battery_out_of_range")
    if rssi < -120 or rssi > 0:
        return SensorReading(vibe, False, batt, rssi, valid=False, reason="rssi_out_of_range")

    return SensorReading(
        vibration_raw=vibe,
        vibration_detected=vibe >= vibe_alarm_threshold,
        battery_mv=batt,
        rssi_dbm=rssi,
        valid=True,
        reason="ok",
    )


def should_transmit_reading(
    current_vibe: int,
    last_sent_vibe: Optional[int],
    engine_state: str,
    last_engine_state: Optional[str],
    elapsed_seconds: float,
    delta_threshold: int = 250,
    alarm_threshold: int = 1800,
    heartbeat_interval: float = 30.0,
) -> bool:
    """Send-on-Change + Frequency Reduction optimization (O(1) time & space)."""
    if last_sent_vibe is None or last_engine_state is None:
        return True
    if engine_state != last_engine_state:
        return True
    if current_vibe >= alarm_threshold:
        return True
    if abs(current_vibe - last_sent_vibe) >= delta_threshold:
        return True
    return elapsed_seconds >= heartbeat_interval


class TelemetryBatchBuffer:
    """Bounded FIFO ring buffer for offline resilience and HTTP batching."""

    def __init__(self, max_capacity: int = 100, batch_size: int = 10) -> None:
        self._buffer: deque[dict[str, Any]] = deque(maxlen=max_capacity)
        self.batch_size = batch_size

    def push(self, item: dict[str, Any]) -> None:
        self._buffer.append(item)

    def ready_for_flush(self) -> bool:
        return len(self._buffer) >= self.batch_size

    def pop_batch(self) -> list[dict[str, Any]]:
        count = min(self.batch_size, len(self._buffer))
        return [self._buffer.popleft() for _ in range(count)]

    def __len__(self) -> int:
        return len(self._buffer)


def encrypt_command_packet(
    pin: str,
    command: str,
    nonce: str,
    timestamp: int,
    aes_key: bytes,
    hmac_key: bytes,
) -> dict[str, str]:
    """Encrypt command JSON with AES-128-CBC + PKCS7 + HMAC-SHA-256 (Encrypt-then-MAC)."""
    if len(aes_key) != 16:
        raise ValueError("AES-128 key must be 16 bytes")

    plain = json.dumps(
        {"pin": pin, "command": command, "nonce": nonce, "timestamp": timestamp},
        separators=(",", ":"),
    ).encode("utf-8")

    iv = os.urandom(16)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(plain) + padder.finalize()

    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(iv))
    encryptor = cipher.encryptor()
    ciphertext = encryptor.update(padded) + encryptor.finalize()

    iv_b64 = base64.b64encode(iv).decode("ascii")
    cipher_b64 = base64.b64encode(ciphertext).decode("ascii")
    mac = hmac.new(hmac_key, f"{iv_b64}:{cipher_b64}".encode("utf-8"), hashlib.sha256).hexdigest()

    return {"iv": iv_b64, "ciphertext": cipher_b64, "hmac": mac}


def verify_and_decrypt_command(
    packet: dict[str, str],
    aes_key: bytes,
    hmac_key: bytes,
    seen_nonces: set[str],
) -> tuple[bool, str, Optional[dict[str, Any]]]:
    """Verify HMAC, decrypt AES-128-CBC, and enforce replay nonce protection."""
    iv_b64 = packet.get("iv", "")
    cipher_b64 = packet.get("ciphertext", "")
    received_mac = packet.get("hmac", "")

    expected_mac = hmac.new(
        hmac_key,
        f"{iv_b64}:{cipher_b64}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected_mac, received_mac):
        return False, "INVALID_HMAC", None

    try:
        iv = base64.b64decode(iv_b64)
        ciphertext = base64.b64decode(cipher_b64)
        cipher = Cipher(algorithms.AES(aes_key), modes.CBC(iv))
        decryptor = cipher.decryptor()
        padded = decryptor.update(ciphertext) + decryptor.finalize()

        unpadder = padding.PKCS7(128).unpadder()
        plain = unpadder.update(padded) + unpadder.finalize()
        data = json.loads(plain.decode("utf-8"))
    except Exception:
        return False, "AES_DECRYPT_FAILED", None

    nonce = str(data.get("nonce", ""))
    if len(nonce) < 6 or nonce in seen_nonces:
        return False, "REPLAY_BLOCKED", None

    seen_nonces.add(nonce)
    return True, "EXECUTED", data
