from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.ai_service import analyze_telemetry_with_ai
from app.database import Base, engine, get_db
from app.models import AiAnalysisLog, CommandLog, Device, SecurityEventLog, TelemetryRecord, utc_now
from app.queue_worker import archive_queue
from app.schemas import (
    AiAnalysisResult,
    AiAnalyzeRequest,
    CommandLogIn,
    DeviceRegisterRequest,
    DeviceRegisterResponse,
    HumanDecisionRequest,
    TelemetryBatchIn,
    TelemetryIn,
    TelemetryOut,
)
from app.security import authenticate_device, generate_device_token, hash_token, rate_limiter, verify_admin_key


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    archive_queue.start()
    yield
    await archive_queue.stop()


app = FastAPI(
    title="Smart Vehicle Security IoT API",
    version="1.0.0",
    description="Backend API perantara IoT (ESP32 SW-420/Relay), Android Native, dan AI Gemini.",
    lifespan=lifespan,
)


def _store_telemetry_item(
    db: Session,
    device: Device,
    item: TelemetryIn,
) -> tuple[bool, bool, bool]:
    """Persist a single telemetry item idempotently.

    Returns (is_duplicate, alert_triggered, queued).
    """
    existing = db.query(TelemetryRecord).filter(TelemetryRecord.event_id == item.event_id).first()
    if existing is not None:
        return True, False, False

    recorded_naive = item.recorded_at.replace(tzinfo=None)
    record = TelemetryRecord(
        device_id=device.device_id,
        event_id=item.event_id,
        vibration_raw=item.vibration_raw,
        vibration_detected=item.vibration_detected,
        battery_mv=item.battery_mv,
        rssi_dbm=item.rssi_dbm,
        latitude=item.latitude,
        longitude=item.longitude,
        engine_state=item.engine_state,
        recorded_at=recorded_naive,
    )
    db.add(record)
    device.last_seen = utc_now()
    device.relay_state = "OFF" if item.engine_state == "MATI" else "ON"

    # Real-time critical path: immediate alert when vibration occurs while engine is MATI
    alert_triggered = item.engine_state == "MATI" and (item.vibration_detected or item.vibration_raw >= 1800)
    if alert_triggered:
        db.add(
            SecurityEventLog(
                device_id=device.device_id,
                event_type="ANOMALY_ALERT",
                summary=f"Getaran terdeteksi (raw={item.vibration_raw}) saat mesin MATI.",
            )
        )

    db.commit()
    queued = archive_queue.enqueue(
        device_id=device.device_id,
        event_id=item.event_id,
        vibration_raw=item.vibration_raw,
        engine_state=item.engine_state,
    )
    return False, alert_triggered, queued


DASHBOARD_HTML_PATH = Path(__file__).resolve().parent / "static" / "dashboard.html"


@app.get("/", response_class=HTMLResponse)
def dashboard_page():
    """Serve live IoT monitoring dashboard for browser & demo verification."""
    return DASHBOARD_HTML_PATH.read_text(encoding="utf-8")


@app.get("/api/v1/dashboard/overview")
def dashboard_overview(db: Session = Depends(get_db)):
    """Return aggregated devices, recent telemetry, security logs, and AI decisions."""
    devices = db.query(Device).order_by(Device.id.asc()).all()
    device_rows = []
    for d in devices:
        latest = (
            db.query(TelemetryRecord)
            .filter(TelemetryRecord.device_id == d.device_id)
            .order_by(TelemetryRecord.recorded_at.desc(), TelemetryRecord.id.desc())
            .first()
        )
        device_rows.append(
            {
                "device_id": d.device_id,
                "device_name": d.device_name,
                "vehicle_plate": d.vehicle_plate,
                "firmware_version": d.firmware_version,
                "relay_state": d.relay_state,
                "is_revoked": d.is_revoked,
                "last_seen": d.last_seen.isoformat() if d.last_seen else None,
                "latest_telemetry": (
                    {
                        "vibration_raw": latest.vibration_raw,
                        "vibration_detected": latest.vibration_detected,
                        "battery_mv": latest.battery_mv,
                        "rssi_dbm": latest.rssi_dbm,
                        "engine_state": latest.engine_state,
                    }
                    if latest
                    else None
                ),
            }
        )

    recent_telemetry = (
        db.query(TelemetryRecord)
        .order_by(TelemetryRecord.id.desc())
        .limit(20)
        .all()
    )
    security_events = (
        db.query(SecurityEventLog)
        .order_by(SecurityEventLog.id.desc())
        .limit(12)
        .all()
    )
    ai_analyses = (
        db.query(AiAnalysisLog)
        .order_by(AiAnalysisLog.id.desc())
        .limit(10)
        .all()
    )
    return {
        "summary": {
            "total_devices": len(devices),
            "total_telemetry": db.query(TelemetryRecord).count(),
            "total_security_events": db.query(SecurityEventLog).count(),
            "archive_queue_processed": archive_queue.processed_count,
        },
        "devices": device_rows,
        "recent_telemetry": [
            {
                "device_id": r.device_id,
                "vibration_raw": r.vibration_raw,
                "vibration_detected": r.vibration_detected,
                "engine_state": r.engine_state,
                "recorded_at": r.recorded_at.isoformat(),
            }
            for r in recent_telemetry
        ],
        "security_events": [
            {
                "device_id": s.device_id,
                "event_type": s.event_type,
                "summary": s.summary,
                "created_at": s.created_at.isoformat(),
            }
            for s in security_events
        ],
        "ai_analyses": [
            {
                "id": a.id,
                "device_id": a.device_id,
                "risk_level": a.risk_level,
                "recommended_action": a.recommended_action,
                "human_decision": a.human_decision,
                "explanation": a.explanation,
                "ai_provider": a.ai_provider,
            }
            for a in ai_analyses
        ],
    }


@app.get("/health")
def health_check():
    """Health check endpoint for monitoring & CI/CD smoke verification."""
    return {
        "status": "ok",
        "service": "smart-vehicle-iot-backend",
        "archive_queue_pending": archive_queue.pending_count,
        "archive_queue_processed": archive_queue.processed_count,
    }


@app.post("/api/v1/devices/register", response_model=DeviceRegisterResponse, status_code=status.HTTP_201_CREATED)
def register_device(
    payload: DeviceRegisterRequest,
    _: None = Depends(verify_admin_key),
    db: Session = Depends(get_db),
):
    """Register an IoT device and issue a revocable per-device bearer token."""
    existing = db.query(Device).filter(Device.device_id == payload.device_id).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Device '{payload.device_id}' already registered",
        )

    raw_token = generate_device_token()
    device = Device(
        device_id=payload.device_id,
        device_name=payload.device_name,
        vehicle_plate=payload.vehicle_plate,
        firmware_version=payload.firmware_version,
        token_hash=hash_token(raw_token),
    )
    db.add(device)
    db.commit()
    return DeviceRegisterResponse(
        device_id=device.device_id,
        device_name=device.device_name,
        device_token=raw_token,
        firmware_version=device.firmware_version,
        message="Simpan token ini secara aman; token hanya ditampilkan sekali.",
    )


@app.post("/api/v1/devices/{device_id}/revoke")
def revoke_device_token(
    device_id: str,
    _: None = Depends(verify_admin_key),
    db: Session = Depends(get_db),
):
    """Revoke a compromised IoT device token immediately."""
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    device.is_revoked = True
    device.is_active = False
    db.add(
        SecurityEventLog(
            device_id=device_id,
            event_type="TOKEN_REVOKED",
            summary="Token perangkat dicabut oleh administrator.",
        )
    )
    db.commit()
    return {"status": "revoked", "device_id": device_id}


@app.post("/api/v1/iot/telemetry", response_model=TelemetryOut, status_code=status.HTTP_201_CREATED)
def ingest_telemetry(
    payload: TelemetryIn,
    response: Response,
    device: Device = Depends(authenticate_device),
    db: Session = Depends(get_db),
):
    """Receive single sensor telemetry JSON from IoT device with idempotency and rate limit."""
    rate_limiter.check(device.device_id)
    is_duplicate, alert_triggered, queued = _store_telemetry_item(db, device, payload)
    if is_duplicate:
        response.status_code = status.HTTP_200_OK
        return TelemetryOut(
            status="duplicate_ignored",
            duplicate=True,
            event_id=payload.event_id,
            alert_triggered=False,
            queued_for_archive=False,
        )

    return TelemetryOut(
        status="accepted",
        duplicate=False,
        event_id=payload.event_id,
        alert_triggered=alert_triggered,
        queued_for_archive=queued,
    )


@app.post("/api/v1/iot/telemetry/batch", status_code=status.HTTP_201_CREATED)
def ingest_telemetry_batch(
    payload: TelemetryBatchIn,
    device: Device = Depends(authenticate_device),
    db: Session = Depends(get_db),
):
    """Receive batched sensor telemetry to reduce HTTP overhead and power consumption."""
    rate_limiter.check(device.device_id)
    inserted = 0
    duplicates = 0
    alerts = 0
    for item in payload.items:
        is_dup, alert, _ = _store_telemetry_item(db, device, item)
        if is_dup:
            duplicates += 1
        else:
            inserted += 1
        if alert:
            alerts += 1
    return {
        "status": "batch_processed",
        "device_id": device.device_id,
        "inserted": inserted,
        "duplicates_ignored": duplicates,
        "alerts_triggered": alerts,
    }


@app.get("/api/v1/iot/devices/{device_id}/status")
def get_device_status(device_id: str, db: Session = Depends(get_db)):
    """Return latest device state, telemetry, and recent security events for Android dashboard."""
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")

    latest = (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.device_id == device_id)
        .order_by(TelemetryRecord.recorded_at.desc(), TelemetryRecord.id.desc())
        .first()
    )
    security_logs = (
        db.query(SecurityEventLog)
        .filter(SecurityEventLog.device_id == device_id)
        .order_by(SecurityEventLog.created_at.desc(), SecurityEventLog.id.desc())
        .limit(10)
        .all()
    )
    return {
        "device_id": device.device_id,
        "device_name": device.device_name,
        "vehicle_plate": device.vehicle_plate,
        "firmware_version": device.firmware_version,
        "relay_state": device.relay_state,
        "is_active": device.is_active and not device.is_revoked,
        "last_seen": device.last_seen.isoformat() if device.last_seen else None,
        "latest_telemetry": (
            {
                "event_id": latest.event_id,
                "vibration_raw": latest.vibration_raw,
                "vibration_detected": latest.vibration_detected,
                "battery_mv": latest.battery_mv,
                "rssi_dbm": latest.rssi_dbm,
                "latitude": latest.latitude,
                "longitude": latest.longitude,
                "engine_state": latest.engine_state,
                "recorded_at": latest.recorded_at.isoformat(),
            }
            if latest
            else None
        ),
        "security_events": [
            {
                "event_type": log.event_type,
                "summary": log.summary,
                "created_at": log.created_at.isoformat(),
            }
            for log in security_logs
        ],
    }


@app.post("/api/v1/iot/commands/log", status_code=status.HTTP_201_CREATED)
def log_command_event(
    payload: CommandLogIn,
    device: Device = Depends(authenticate_device),
    db: Session = Depends(get_db),
):
    """Record MQTT command verification outcome (EXECUTED, INVALID_HMAC, REPLAY_BLOCKED)."""
    if payload.device_id != device.device_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Device ID mismatch")

    existing_nonce = (
        db.query(CommandLog)
        .filter(CommandLog.device_id == device.device_id, CommandLog.nonce == payload.nonce)
        .first()
    )
    if existing_nonce is not None:
        db.add(
            SecurityEventLog(
                device_id=device.device_id,
                event_type="REPLAY_BLOCKED",
                summary=f"Nonce duplikat terdeteksi: {payload.nonce}",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="REPLAY_BLOCKED: Nonce has already been used",
        )

    cmd_log = CommandLog(
        device_id=device.device_id,
        command=payload.command,
        nonce=payload.nonce,
        hmac_valid=payload.hmac_valid,
        status=payload.status,
    )
    db.add(cmd_log)
    if payload.status in {"INVALID_HMAC", "REPLAY_BLOCKED"}:
        db.add(
            SecurityEventLog(
                device_id=device.device_id,
                event_type=payload.status,
                summary=f"Perintah {payload.command} ditolak ({payload.status}).",
            )
        )
    elif payload.status == "EXECUTED":
        device.relay_state = "OFF" if payload.command == "ENGINE_KILL" else "ON"

    db.commit()
    return {"status": "logged", "command_status": payload.status}


@app.post("/api/v1/ai/analyze-sensor", response_model=AiAnalysisResult)
async def analyze_sensor_anomalies(
    payload: AiAnalyzeRequest,
    db: Session = Depends(get_db),
):
    """Intermediary endpoint: analyze recent IoT telemetry using Gemini AI safely."""
    device = db.query(Device).filter(Device.device_id == payload.device_id).first()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")

    cutoff = utc_now() - timedelta(minutes=payload.window_minutes)
    records = (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.device_id == payload.device_id, TelemetryRecord.recorded_at >= cutoff)
        .order_by(TelemetryRecord.recorded_at.desc())
        .limit(20)
        .all()
    )

    result = await analyze_telemetry_with_ai(payload.device_id, records)
    log = AiAnalysisLog(
        device_id=payload.device_id,
        risk_level=result["risk_level"],
        anomaly_detected=result["anomaly_detected"],
        explanation=result["explanation"],
        recommended_action=result["recommended_action"],
        confidence=result["confidence"],
        requires_human_confirmation=result["requires_human_confirmation"],
        human_decision="PENDING" if result["requires_human_confirmation"] else "AUTO_MONITOR",
        ai_provider=result["ai_provider"],
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    return AiAnalysisResult(
        analysis_id=log.id,
        device_id=log.device_id,
        risk_level=log.risk_level,
        anomaly_detected=log.anomaly_detected,
        explanation=log.explanation,
        recommended_action=log.recommended_action,
        confidence=log.confidence,
        requires_human_confirmation=log.requires_human_confirmation,
        human_decision=log.human_decision,
        ai_provider=log.ai_provider,
    )


@app.post("/api/v1/ai/decisions/{analysis_id}/confirm")
def confirm_ai_decision(
    analysis_id: int,
    payload: HumanDecisionRequest,
    db: Session = Depends(get_db),
):
    """Record human-in-the-loop approval or dismissal before any critical relay action."""
    log = db.query(AiAnalysisLog).filter(AiAnalysisLog.id == analysis_id).first()
    if log is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI analysis record not found")

    log.human_decision = payload.decision
    db.add(
        SecurityEventLog(
            device_id=log.device_id,
            event_type="HUMAN_IN_THE_LOOP",
            summary=f"Keputusan pengguna untuk analisis #{analysis_id}: {payload.decision}",
        )
    )
    db.commit()
    return {
        "analysis_id": analysis_id,
        "device_id": log.device_id,
        "human_decision": log.human_decision,
    }
