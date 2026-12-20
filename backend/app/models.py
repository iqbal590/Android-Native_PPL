from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint

from app.database import Base


def utc_now() -> datetime:
    """Return current naive UTC datetime for consistent DB storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Device(Base):
    """Registered IoT vehicle node with per-device revocable token hash."""

    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), unique=True, nullable=False, index=True)
    device_name = Column(String(120), nullable=False)
    vehicle_plate = Column(String(32), nullable=False, default="")
    token_hash = Column(String(64), nullable=False)
    firmware_version = Column(String(32), nullable=False, default="1.0.0")
    relay_state = Column(String(16), nullable=False, default="ON")
    is_active = Column(Boolean, nullable=False, default=True)
    is_revoked = Column(Boolean, nullable=False, default=False)
    last_seen = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class TelemetryRecord(Base):
    """Time-series sensor reading sent by ESP32 vehicle node."""

    __tablename__ = "telemetry_records"
    __table_args__ = (
        Index("idx_telemetry_device_time", "device_id", "recorded_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), ForeignKey("devices.device_id", ondelete="CASCADE"), nullable=False)
    event_id = Column(String(64), unique=True, nullable=False, index=True)
    vibration_raw = Column(Integer, nullable=False)
    vibration_detected = Column(Boolean, nullable=False)
    battery_mv = Column(Integer, nullable=False)
    rssi_dbm = Column(Integer, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    engine_state = Column(String(16), nullable=False)
    recorded_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class CommandLog(Base):
    """Audit trail for encrypted ENGINE_KILL / ENGINE_START commands and nonces."""

    __tablename__ = "command_logs"
    __table_args__ = (
        UniqueConstraint("device_id", "nonce", name="uq_device_nonce"),
        Index("idx_command_device_time", "device_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), nullable=False)
    command = Column(String(32), nullable=False)
    nonce = Column(String(64), nullable=False)
    hmac_valid = Column(Boolean, nullable=False)
    status = Column(String(32), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class SecurityEventLog(Base):
    """Security incident log (INVALID_HMAC, REPLAY_BLOCKED, UNAUTHORIZED, ANOMALY_ALERT)."""

    __tablename__ = "security_event_logs"
    __table_args__ = (
        Index("idx_security_device_time", "device_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), nullable=False)
    event_type = Column(String(48), nullable=False, index=True)
    summary = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class AiAnalysisLog(Base):
    """AI anomaly analysis history and human-in-the-loop confirmation decisions."""

    __tablename__ = "ai_analysis_logs"
    __table_args__ = (
        Index("idx_ai_device_time", "device_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), nullable=False)
    risk_level = Column(String(16), nullable=False)
    anomaly_detected = Column(Boolean, nullable=False)
    explanation = Column(Text, nullable=False)
    recommended_action = Column(String(64), nullable=False)
    confidence = Column(Float, nullable=False)
    requires_human_confirmation = Column(Boolean, nullable=False, default=True)
    human_decision = Column(String(32), nullable=False, default="PENDING")
    ai_provider = Column(String(32), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)
