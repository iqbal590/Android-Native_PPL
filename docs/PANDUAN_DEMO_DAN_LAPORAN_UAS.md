# Panduan Demo Visual (5–7 Menit) & Materi Laporan UAS — Jalur C (IoT)

**Jalur Dipilih:** **Jalur C — IoT (ESP32 + Server FastAPI/MySQL + Dashboard Android Native)**  
**Judul Proyek:** Sistem Kendaraan Pintar Pengamanan Komunikasi Data IoT Menggunakan Protokol MQTT dan Enkripsi AES-128-CBC + HMAC-SHA-256

---

## Bagian A: Urutan Demo Rekam Layar (5–7 Menit) & Daftar Screenshot

### Persiapan Sebelum Rekam Layar
1. Jalankan server backend:
   ```powershell
   .\scripts\start_demo.ps1
   ```
2. (Agar HP dengan **Data Seluler** & **Wokwi** bisa terhubung ke laptop) jalankan di terminal baru:
   ```powershell
   cloudflared tunnel --url http://127.0.0.1:8000
   ```
   Salin URL HTTPS (`https://xxxx.trycloudflare.com`).
3. Jalankan skenario data & kegagalan real-time:
   ```powershell
   .\backend\.venv\Scripts\python.exe simulator/run_uas_demo_scenarios.py --base-url http://127.0.0.1:8000
   ```
4. Buka di browser:
   - Tab 1: `http://127.0.0.1:8000/` (**Live Dashboard IoT**)
   - Tab 2: `http://127.0.0.1:8000/docs` (**Swagger API**)
   - Tab 3: **Wokwi ESP32** (kode dari `firmware/wokwi/esp32_smart_vehicle.ino` + `diagram.json` + `libraries.txt`)
5. Di HP Android: install `app-debug.apk`, tekan **⚙️ Server**, tempel URL `https://xxxx.trycloudflare.com/`, lalu uji dengan **WiFi** dan **Data Seluler**.

### Alur Rekaman 5–7 Menit
1. **Menit 0–1 (Arsitektur & Koneksi WiFi/Seluler):** Tunjukkan Dashboard Web (`/`) dan Aplikasi Android (`🟢 ONLINE (WiFi)` lalu pindah ke `🟢 ONLINE (Seluler)`).
2. **Menit 1–3 (Alur Utama):**
   - Di Wokwi ESP32 (atau `iot_device_simulator.py`), tampilkan koneksi MQTT QoS 1.
   - Di Android, masukkan PIN (`123456`), tekan **🚨 ENGINE KILL** → tunjukkan payload terenkripsi AES-128-CBC + HMAC terkirim, GPIO 26 di Wokwi berubah LOW (LED menyala / status `MATI`).
   - Tekan **🔄 Sinkron Status** → data getaran SW-420, baterai, dan RSSI tersinkron dari backend.
3. **Menit 3–4 (Skenario Gagal & Keamanan):**
   - Tunjukkan terminal output `run_uas_demo_scenarios.py`: `401` (tanpa token), `422` (nilai sensor ekstrem `99999`), `200` (duplikat `event_id` idempoten), `409` (`REPLAY_BLOCKED`), `403` (token dicabut).
   - Tunjukkan tabel **Log Keamanan** di Dashboard Web (`/`).
4. **Menit 4–5 (Fitur AI & Human-in-the-Loop):**
   - Di Android tekan **🤖 Cek Anomali AI** → muncul ringkasan risiko `CRITICAL` + dialog konfirmasi manusia (*Human-in-the-Loop*) → pilih **Ya, Putus Mesin** atau **Abaikan**.
5. **Menit 5–6 (Sebelum vs Sesudah Optimasi):**
   - Jalankan `.\backend\.venv\Scripts\python.exe simulator/benchmark_200_devices.py` di terminal dan tunjukkan penghematan request/payload/energi 5 vs 200 perangkat.

---

## Bagian B: Ringkasan Data Nyata untuk Jawaban Soal 1–6 (Jalur C: IoT)

### Soal 1: Pengujian dan Debugging
* **2 Fitur Utama:** (1) Kendali Relay `ENGINE_KILL`/`ENGINE_START` terenkripsi AES-128-CBC + HMAC-SHA-256 + Nonce; (2) Pengiriman & pemantauan telemetri sensor getar SW-420 via HTTP/MQTT.
* **6+ Skenario Pengujian (jalankan `run_uas_demo_scenarios.py` & `pytest` untuk bukti screenshot):**
  1. Berhasil kirim telemetri normal → HTTP `201 Created`.
  2. Duplikasi data (`event_id` sama) → HTTP `200 OK` (`duplicate_ignored`, tidak tersimpan ganda).
  3. Akses tidak sah tanpa Bearer token → HTTP `401 Unauthorized`.
  4. Token perangkat dicabut (*revoke*) → HTTP `403 Forbidden`.
  5. Perangkat tidak terdaftar → HTTP `404 Not Found`.
  6. Kondisi ekstrem sensor (`vibration_raw=99999`, `latitude=200.0`, `NaN`, atau kosong) → HTTP `422 Unprocessable Entity` / ditolak `parse_and_validate_sensor()`.
  7. *Replay attack* (nonce perintah diulang) → HTTP `409 Conflict` (`REPLAY_BLOCKED`) & dicatat ke `security_event_logs`.
* **Temuan Bug & Perbaikan Nyata di Proyek Ini:**
  - *Gejala:* `MainActivity.kt` gagal compile (typo `}r`, konflik `GoogleMap` vs `osmdroid` di `activity_main.xml`) dan enkripsi awal masih memakai `AES/ECB/PKCS5Padding` tanpa IV/HMAC/Nonce.
  - *Perbaikan:* Migrasi penuh ke `osmdroid`, membuat `CryptoEngineHelper.kt` (AES-128-CBC + random IV + HMAC-SHA-256 + Nonce), dan verifikasi ulang dengan `CryptoEngineHelperTest.kt` + `./gradlew testDebugUnitTest`.
* **Pengujian Otomatis (Terstruktur):**
  - `simulator/test_sensor_and_crypto.py` (3 unit test fungsi pembacaan sensor SW-420 ekstrem/kosong/`NaN`, *send-on-change*, dan AES-CBC + HMAC + Replay).
  - `backend/tests/test_api_and_security.py` (5 integration test API & keamanan).
  - `app/src/test/java/com/iqbal/skripsi_iqbal/CryptoEngineHelperTest.kt` (3 Android JUnit test).

### Soal 2: Performa, Skalabilitas, dan Efisiensi
* **Teknik yang Diterapkan:**
  1. **Send-on-Change (Delta Filtering) + Penurunan Frekuensi Heartbeat** (`should_transmit_reading()`): hanya kirim langsung bila perubahan getaran `>= 250`, terdeteksi alarm (`>= 1800`), status mesin berubah, atau heartbeat 30 detik. Kompleksitas: **O(1)** waktu dan **O(1)** ruang per siklus pembacaan.
  2. **Batching & Offline Ring Buffer (`deque(maxlen=100)`)**: menggabungkan hingga 10 pembacaan dalam 1 HTTP POST `/api/v1/iot/telemetry/batch`, sehingga overhead header TCP/TLS/HTTP turun drastis. Operasi `push()` dan `pop_batch()` bernilai **O(1)** amortized (total **O(k)** untuk ukuran batch `k`).
  3. **Pengindeksan Database & Antrean Asinkron:** Indeks komposit `(device_id, recorded_at)` menurunkan pencarian dari **O(n)** *full table scan* menjadi **O(log n)** B-Tree, dan `asyncio.Queue` memisahkan peringatan kritis (*real-time*) dari pengarsipan log historis (*deferred*).
* **Tabel Hasil Benchmark Nyata (`simulator/benchmark_200_devices.py`, simulasi 60 detik):**

| Skala | Kondisi | HTTP Request | Payload | Avg Latency | Estimasi Energi TX |
| :--- | :--- | :---: | :---: | :---: | :---: |
| 5 Perangkat | Sebelum (Polling 1s) | 300 | 75,83 KB | 8,94 ms | 5,94 mWh |
| 5 Perangkat | Sesudah (Send-on-Change + Batch) | **5 (-98,3%)** | **6,37 KB (-91,6%)** | 27,55 ms | **0,099 mWh (-98,3%)** |
| 200 Perangkat | Sebelum (Polling 1s) | 12.000 | 3.056,64 KB | 9,82 ms | 237,6 mWh |
| 200 Perangkat | Sesudah (Send-on-Change + Batch) | **200 (-98,3%)** | **256,84 KB (-91,6%)** | 39,61 ms | **3,96 mWh (-98,3%)** |

* **Proses Langsung vs Tunda:**
  - *Langsung (Real-Time):* Eksekusi `ENGINE_KILL` (GPIO 26) & pencatatan `ANOMALY_ALERT` saat getaran terdeteksi ketika mesin `MATI`.
  - *Ditunda / Diantrekan:* Pengarsipan metrik telemetri periodik melalui `DeferredArchiveQueue` (`asyncio.Queue`) dan batch log non-kritis.

### Soal 3: Kesiapan Rilis & Pemeliharaan
* Lihat checklist keamanan, backup MySQL (`schema.sql` & `mysqldump`), pemantauan (`/health`), CI/CD (`.github/workflows/ci-iot.yml`), dan prosedur rollback di [API_AND_RELEASE.md](file:///D:/Backup,Skripsi/skripsi_iqbal/docs/API_AND_RELEASE.md).

### Soal 4: Integrasi API & Interoperabilitas
* Peran **IoT Pengirim Data:** Perangkat mengirim JSON ke `POST /api/v1/iot/telemetry` menggunakan header `X-Device-Id` + `Authorization: Bearer <token_per_perangkat>` (hash SHA-256 disimpan di DB, dapat dicabut via `/revoke` → `403`).
* Alasan lewat API (bukan langsung ke DB): (1) Kredensial DB tidak boleh ditanam di firmware ESP32 yang bisa dibaca ulang (*flash dump*); (2) API melakukan validasi skema (`422`), idempotensi (`200`), *rate limiting* (`429`), dan pencabutan token (`403`) secara terpusat.

### Soal 5: Integrasi AI ke dalam Aplikasi
* **Fitur AI:** Deteksi anomali sensor getar SW-420 saat mesin `MATI` + penjelasan risiko + rekomendasi tindakan (`backend/app/ai_service.py`).
* **Prompt Buruk vs Perbaikan:**
  - *Kurang baik:* `"Cek data sensor motor ini: [2450, 2900] apakah dicuri? Jawab bebas."` → berisiko halusinasi, format tidak terstruktur, rentan *prompt injection*.
  - *Perbaikan (di `build_sensor_prompt()`):* Menetapkan **Peran**, **Konteks** (skala ADC 0–4095, ambang `1800`, status mesin), **Tugas**, **Format JSON ketat**, serta **Batasan** + isolasi tag `<sensor_data>` dan aturan larangan mematikan mesin otomatis.
* **Koneksi Aman:** Kunci `GEMINI_API_KEY` hanya berada di `backend/.env` (server perantara), dilengkapi `timeout=8.0s`, `retry=3`, *exponential backoff*, validasi output (`validate_ai_payload()`), serta *fallback* deterministik.
* **Human-in-the-Loop:** `requires_human_confirmation` dipaksa `true` pada risiko `HIGH`/`CRITICAL`; aplikasi Android memunculkan dialog konfirmasi pemilik sebelum mengirim `ENGINE_KILL` dan mencatat ke `/api/v1/ai/decisions/{id}/confirm`.
* **Perlu RAG?** **Tidak.** Fitur ini menganalisis data telemetri numerik *time-series* 15 menit terakhir yang ukurannya kecil (< 20 baris JSON) sehingga langsung masuk ke konteks prompt tanpa basis vektor/dokumen eksternal.
* **2 Risiko Keamanan & Mitigasi:** (1) *Prompt Injection* via payload → mitigasi validasi numerik ketat Pydantic + tag `<sensor_data>`; (2) *Keputusan otomatis berbahaya* (mesin mati mendadak di jalan akibat salah deteksi AI) → mitigasi wajib konfirmasi manusia + PIN.

### Soal 6: Analisis Kasus Terpadu (Pilih 2 dari 3)
1. **Lancar untuk 5 perangkat tetapi bermasalah untuk 200 perangkat:** Pada polling 1 detik tanpa optimasi, 200 perangkat menghasilkan **12.000 request/menit** (~3,05 MB/menit) sehingga antrean koneksi penuh dan database terkunci. Solusi: **Send-on-Change + Batching** (terbukti turun menjadi **200 request/menit**), *rate limiting*, indeks `(device_id, recorded_at)`, dan `asyncio.Queue` untuk pengarsipan.
2. **Fitur AI memberi jawaban keliru yang meyakinkan:** Misalnya AI memprediksi pencurian `CRITICAL` padahal getaran berasal dari petir/jalan berlubang. Lapisan pengaman: validasi skema & rentang kepercayaan di backend, penanda risiko, **Human-in-the-Loop** (dialog konfirmasi Android sebelum `ENGINE_KILL` + verifikasi PIN), serta pencatatan keputusan di `ai_analysis_logs`. AI **tidak boleh** berjalan otomatis saat kendaraan berstatus `NYALA`/sedang melaju atau tanpa konfirmasi pemilik.
