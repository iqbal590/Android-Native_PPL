from datetime import datetime
import math
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class DeviceRegisterRequest(BaseModel):
    device_id: str = Field(..., min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    device_name: str = Field(..., min_length=2, max_length=120)
    vehicle_plate: str = Field(default="", max_length=32)
    firmware_version: str = Field(default="1.0.0", max_length=32)


class DeviceRegisterResponse(BaseModel):
    device_id: str
    device_name: str
    device_token: str
    firmware_version: str
    message: str


class TelemetryIn(BaseModel):
    event_id: str = Field(..., min_length=4, max_length=64)
    vibration_raw: int = Field(..., ge=0, le=4095)
    vibration_detected: bool
    battery_mv: int = Field(..., ge=0, le=20000)
    rssi_dbm: int = Field(..., ge=-120, le=0)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    engine_state: Literal["MATI", "NYALA"]
    recorded_at: datetime

    @field_validator("latitude", "longitude")
    @classmethod
    def check_finite_coord(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Coordinate must be finite")
        return value


class TelemetryBatchIn(BaseModel):
    items: list[TelemetryIn] = Field(..., min_length=1, max_length=100)


class TelemetryOut(BaseModel):
    status: str
    duplicate: bool
    event_id: str
    alert_triggered: bool
    queued_for_archive: bool


class CommandLogIn(BaseModel):
    device_id: str = Field(..., min_length=3, max_length=64)
    command: Literal["ENGINE_KILL", "ENGINE_START"]
    nonce: str = Field(..., min_length=6, max_length=64)
    hmac_valid: bool
    status: Literal["EXECUTED", "INVALID_HMAC", "REPLAY_BLOCKED"]


class AiAnalyzeRequest(BaseModel):
    device_id: str = Field(..., min_length=3, max_length=64)
    window_minutes: int = Field(default=15, ge=1, le=1440)


class AiAnalysisResult(BaseModel):
    analysis_id: int
    device_id: str
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    anomaly_detected: bool
    explanation: str
    recommended_action: Literal["MONITOR", "SOUND_ALARM", "REQUEST_ENGINE_KILL_CONFIRMATION"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    requires_human_confirmation: bool
    human_decision: str
    ai_provider: str


class HumanDecisionRequest(BaseModel):
    decision: Literal["APPROVED_ENGINE_KILL", "DISMISSED"]
    note: Optional[str] = Field(default=None, max_length=200)
