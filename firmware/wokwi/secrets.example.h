#pragma once

// Salin file ini menjadi secrets.h dan JANGAN pernah commit secrets.h ke GitHub
#define WIFI_SSID "Wokwi-GUEST"
#define WIFI_PASSWORD ""

#define MQTT_BROKER "broker.hivemq.com"
#define MQTT_PORT 1883
#define MQTT_TOPIC_CMD "skripsi/iqbal/command"
#define MQTT_TOPIC_STATUS "vehicle/telemetry/status"

// URL Backend Publik (Render/Railway/Cloudflare Tunnel) agar jalan di WiFi & Data Seluler
#define BACKEND_TELEMETRY_URL "https://your-backend-domain.example.com/api/v1/iot/telemetry"
#define DEVICE_ID "esp32-motor-01"
#define DEVICE_TOKEN "iot_replace_with_issued_token"

// Kunci AES-128 (16 byte) & HMAC-SHA-256 + PIN (harus sama dengan Android/Backend)
#define AES_SECRET_KEY "IqbalSkripsi128!"
#define HMAC_SECRET_KEY "IqbalHmacSecret256!"
#define VEHICLE_PIN "123456"
