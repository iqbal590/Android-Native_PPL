# Dokumentasi API, Rilis, dan Pemeliharaan (Jalur C - IoT)

## 1. Ringkasan Endpoint Backend (`backend/app/main.py`)

| Metode | Endpoint | Auth | Status Sukses | Status Error | Fungsi |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | Publik | `200` | - | Pemantauan kesehatan server & antrean arsip |
| `POST` | `/api/v1/devices/register` | `X-Admin-Key` | `201` | `401`, `409`, `422` | Registrasi node ESP32 & penerbitan token per perangkat |
| `POST` | `/api/v1/devices/{device_id}/revoke` | `X-Admin-Key` | `200` | `401`, `404` | Pencabutan token perangkat yang dikompromikan |
| `POST` | `/api/v1/iot/telemetry` | `X-Device-Id` + `Bearer` | `201` (baru), `200` (duplikat) | `401`, `403`, `404`, `422`, `429` | Pengiriman data sensor tunggal (idempoten via `event_id`) |
| `POST` | `/api/v1/iot/telemetry/batch` | `X-Device-Id` + `Bearer` | `201` | `401`, `403`, `404`, `422`, `429` | Pengiriman data sensor batch (optimasi hemat kuota & daya) |
| `GET` | `/api/v1/iot/devices/{device_id}/status` | Publik/Dashboard | `200` | `404` | Ambil status relay, telemetri terbaru, dan log keamanan |
| `POST` | `/api/v1/iot/commands/log` | `X-Device-Id` + `Bearer` | `201` | `401`, `403`, `404`, `409`, `422` | Catat eksekusi perintah MQTT & blokir replay (`409`) |
| `POST` | `/api/v1/ai/analyze-sensor` | Dashboard | `200` | `404`, `422` | Analisis anomali sensor via server perantara Gemini AI |
| `POST` | `/api/v1/ai/decisions/{analysis_id}/confirm` | Dashboard | `200` | `404`, `422` | Catat konfirmasi manusia (*human-in-the-loop*) |

### Contoh Payload `POST /api/v1/iot/telemetry`
```json
{
  "event_id": "esp32-motor-01-1797210000-1",
  "vibration_raw": 2450,
  "vibration_detected": true,
  "battery_mv": 3950,
  "rssi_dbm": -62,
  "latitude": -7.6469,
  "longitude": 112.9075,
  "engine_state": "MATI",
  "recorded_at": "2026-12-13T08:30:00Z"
}
```

## 2. Agar Aplikasi Android Terhubung di WiFi & Data Seluler
1. **Jangan memakai IP lokal (`192.168.x.x` / `10.0.2.2`)** pada build rilis. Deploy backend FastAPI ke layanan cloud HTTPS (misalnya Render/Railway/VPS) atau gunakan tunnel HTTPS sementara (`cloudflared tunnel --url http://127.0.0.1:8000`).
2. Masukkan URL HTTPS publik ke `skripsi_iqbal/local.properties` (jangan di-commit):
   ```properties
   BACKEND_BASE_URL=https://nama-service-anda.trycloudflare.com/
   MQTT_BROKER_URL=tcp://broker.hivemq.com:1883
   VEHICLE_DEVICE_ID=esp32-motor-01
   AES_SECRET_KEY=IqbalSkripsi128!
   HMAC_SECRET_KEY=IqbalHmacSecret256!
   ```
3. `MainActivity.kt` sudah memakai `ConnectivityManager.NetworkCallback` + `MqttConnectOptions.isAutomaticReconnect = true` (`keepAliveInterval = 25`) sehingga otomatis reconnect saat berpindah antara **WiFi** dan **Data Seluler**.

## 3. Checklist Rilis & Rollback (Soal 3)
- [ ] Tidak ada file `.env`, `secrets.h`, `local.properties`, atau keystore di GitHub (`ci-iot.yml` memverifikasi otomatis).
- [ ] Seluruh test (`backend/tests/test_api_and_security.py`, `simulator/test_sensor_and_crypto.py`, `CryptoEngineHelperTest.kt`) lulus 100%.
- [ ] Backup MySQL terjadwal sebelum rilis: `mysqldump -u root -p smart_vehicle_iot > backup_pre_release.sql`.
- [ ] Pemantauan `/health` (`archive_queue_pending`) dan tabel `security_event_logs` aktif.
- [ ] **Rencana Rollback:**
  - *Backend:* `git checkout <commit-sebelumnya>` / redeploy tag Docker/versi stabil + restore dump MySQL jika ada perubahan skema.
  - *Firmware ESP32:* siapkan binary firmware versi stabil sebelumnya (`v1.0.0`) untuk di-flash ulang / OTA rollback bila versi baru (`v1.1.0`) menyebabkan kegagalan koneksi atau salah pembacaan GPIO 26.
