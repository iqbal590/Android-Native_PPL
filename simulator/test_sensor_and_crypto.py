import sys
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SIM_DIR))

from sensor_logic import (  # noqa: E402
    TelemetryBatchBuffer,
    encrypt_command_packet,
    parse_and_validate_sensor,
    should_transmit_reading,
    verify_and_decrypt_command,
)


def test_sensor_reading_valid_and_extreme_cases():
    # Normal idle reading
    idle = parse_and_validate_sensor(raw_adc=180, battery_mv=3980, rssi_dbm=-64)
    assert idle.valid is True
    assert idle.vibration_detected is False

    # Strong vibration reading (SW-420 triggered)
    alarm = parse_and_validate_sensor(raw_adc=2750, battery_mv=3920, rssi_dbm=-68)
    assert alarm.valid is True
    assert alarm.vibration_detected is True

    # Empty / None sensor value
    empty = parse_and_validate_sensor(raw_adc=None, battery_mv=3900, rssi_dbm=-70)
    assert empty.valid is False
    assert empty.reason == "empty_sensor_value"

    # NaN sensor value
    nan_val = parse_and_validate_sensor(raw_adc=float("nan"), battery_mv=3900, rssi_dbm=-70)
    assert nan_val.valid is False
    assert nan_val.reason == "non_finite_sensor_value"

    # Extreme out-of-range ADC (> 4095)
    extreme = parse_and_validate_sensor(raw_adc=99999, battery_mv=3900, rssi_dbm=-70)
    assert extreme.valid is False
    assert extreme.reason == "vibration_out_of_adc_range"


def test_send_on_change_and_batch_buffer():
    # Small jitter (<250) within heartbeat window should NOT transmit
    assert should_transmit_reading(200, 180, "MATI", "MATI", elapsed_seconds=5.0) is False
    # Large change (>=250) SHOULD transmit immediately
    assert should_transmit_reading(500, 180, "MATI", "MATI", elapsed_seconds=5.0) is True
    # Heartbeat reached (30s) SHOULD transmit
    assert should_transmit_reading(190, 180, "MATI", "MATI", elapsed_seconds=30.0) is True

    buf = TelemetryBatchBuffer(max_capacity=20, batch_size=5)
    for i in range(5):
        buf.push({"event_id": f"e-{i}"})
    assert buf.ready_for_flush() is True
    batch = buf.pop_batch()
    assert len(batch) == 5
    assert len(buf) == 0


def test_aes_cbc_hmac_and_replay_protection():
    aes_key = b"IqbalSkripsi128!"
    hmac_key = b"IqbalHmacSecret256!"
    seen_nonces: set[str] = set()

    packet = encrypt_command_packet(
        pin="123456",
        command="ENGINE_KILL",
        nonce="nonce-unique-001",
        timestamp=1797210000,
        aes_key=aes_key,
        hmac_key=hmac_key,
    )

    ok, status, data = verify_and_decrypt_command(packet, aes_key, hmac_key, seen_nonces)
    assert ok is True
    assert status == "EXECUTED"
    assert data is not None and data["command"] == "ENGINE_KILL"

    # Replay same packet -> REPLAY_BLOCKED
    ok2, status2, _ = verify_and_decrypt_command(packet, aes_key, hmac_key, seen_nonces)
    assert ok2 is False
    assert status2 == "REPLAY_BLOCKED"

    # Tampered ciphertext -> INVALID_HMAC
    tampered = dict(packet, ciphertext="AAAA" + packet["ciphertext"][4:])
    ok3, status3, _ = verify_and_decrypt_command(tampered, aes_key, hmac_key, seen_nonces)
    assert ok3 is False
    assert status3 == "INVALID_HMAC"
