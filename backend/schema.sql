-- Skema Basis Data MySQL - Sistem Keamanan Kendaraan Pintar IoT
-- Selaras dengan Proposal Skripsi Muhammad Iqbal (23121025)

CREATE DATABASE IF NOT EXISTS smart_vehicle_iot
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE smart_vehicle_iot;

CREATE TABLE IF NOT EXISTS devices (
    id INT AUTO_INCREMENT PRIMARY KEY,
    device_id VARCHAR(64) NOT NULL UNIQUE,
    device_name VARCHAR(120) NOT NULL,
    vehicle_plate VARCHAR(32) NOT NULL DEFAULT '',
    token_hash VARCHAR(64) NOT NULL,
    firmware_version VARCHAR(32) NOT NULL DEFAULT '1.0.0',
    relay_state VARCHAR(16) NOT NULL DEFAULT 'ON',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    is_revoked TINYINT(1) NOT NULL DEFAULT 0,
    last_seen DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_devices_active (is_active, is_revoked)
);

CREATE TABLE IF NOT EXISTS telemetry_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    device_id VARCHAR(64) NOT NULL,
    event_id VARCHAR(64) NOT NULL UNIQUE,
    vibration_raw INT NOT NULL,
    vibration_detected TINYINT(1) NOT NULL,
    battery_mv INT NOT NULL,
    rssi_dbm INT NOT NULL,
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    engine_state VARCHAR(16) NOT NULL,
    recorded_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_telemetry_device_time (device_id, recorded_at),
    CONSTRAINT fk_telemetry_device
      FOREIGN KEY (device_id) REFERENCES devices(device_id)
      ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS command_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    device_id VARCHAR(64) NOT NULL,
    command VARCHAR(32) NOT NULL,
    nonce VARCHAR(64) NOT NULL,
    hmac_valid TINYINT(1) NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_device_nonce (device_id, nonce),
    INDEX idx_command_device_time (device_id, created_at)
);

CREATE TABLE IF NOT EXISTS security_event_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    device_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(48) NOT NULL,
    summary TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_security_device_time (device_id, created_at),
    INDEX idx_security_event_type (event_type)
);

CREATE TABLE IF NOT EXISTS ai_analysis_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    device_id VARCHAR(64) NOT NULL,
    risk_level VARCHAR(16) NOT NULL,
    anomaly_detected TINYINT(1) NOT NULL,
    explanation TEXT NOT NULL,
    recommended_action VARCHAR(64) NOT NULL,
    confidence DOUBLE NOT NULL,
    requires_human_confirmation TINYINT(1) NOT NULL DEFAULT 1,
    human_decision VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    ai_provider VARCHAR(32) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ai_device_time (device_id, created_at)
);
