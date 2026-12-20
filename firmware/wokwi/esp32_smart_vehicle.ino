/*
 * Firmware ESP32 - Smart Vehicle Security (IoT)
 * Selaras dengan Proposal Skripsi Muhammad Iqbal (23121025)
 * Fitur:
 *  - Verifikasi HMAC-SHA-256 (Encrypt-then-MAC)
 *  - Dekripsi AES-128-CBC + PKCS7 unpadding
 *  - Pencegahan Replay Attack dengan Nonce Ring-Buffer
 *  - Eksekusi Relay Engine Kill pada GPIO 26 (Active LOW)
 *  - Pembacaan Sensor Getar SW-420 + Optimasi Send-on-Change & Batching
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <mbedtls/aes.h>
#include <mbedtls/md.h>
#include <mbedtls/base64.h>
#include "secrets.h"

static const int PIN_RELAY = 26;         // Relay Engine Kill (LOW = MATI, HIGH = NYALA)
static const int PIN_ALARM_LED = 25;     // Indikator visual status Engine Kill / Alarm
static const int PIN_SW420_DIG = 27;     // Simulasi output digital SW-420
static const int PIN_SW420_ANA = 34;     // Simulasi intensitas getaran (0..4095)

static const int NONCE_CACHE_SIZE = 32;
static const int VIBE_DELTA_THRESHOLD = 250;
static const int VIBE_ALARM_THRESHOLD = 1800;
static const unsigned long HEARTBEAT_INTERVAL_MS = 30000UL;

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

String nonceCache[NONCE_CACHE_SIZE];
int nonceCacheIdx = 0;

String engineState = "NYALA";
int lastSentVibration = -1;
unsigned long lastSendMs = 0;
unsigned long eventCounter = 0;

// Konversi bytes ke string hex lowercase
String bytesToHex(const uint8_t* data, size_t len) {
  String out;
  out.reserve(len * 2);
  const char hexChars[] = "0123456789abcdef";
  for (size_t i = 0; i < len; i++) {
    out += hexChars[(data[i] >> 4) & 0x0F];
    out += hexChars[data[i] & 0x0F];
  }
  return out;
}

// Constant-time string compare untuk HMAC
bool secureCompare(const String& a, const String& b) {
  if (a.length() != b.length()) return false;
  uint8_t diff = 0;
  for (size_t i = 0; i < a.length(); i++) {
    diff |= (uint8_t)(a[i] ^ b[i]);
  }
  return diff == 0;
}

// Cek apakah nonce sudah pernah dipakai (mencegah replay attack)
bool isNonceUsed(const String& nonce) {
  for (int i = 0; i < NONCE_CACHE_SIZE; i++) {
    if (nonceCache[i] == nonce) return true;
  }
  return false;
}

void recordNonce(const String& nonce) {
  nonceCache[nonceCacheIdx] = nonce;
  nonceCacheIdx = (nonceCacheIdx + 1) % NONCE_CACHE_SIZE;
}

// Hitung HMAC-SHA-256 atas gabungan "iv_b64:cipher_b64"
String computeHmacSha256(const String& message, const char* key) {
  uint8_t hmacOut[32];
  mbedtls_md_context_t ctx;
  mbedtls_md_init(&ctx);
  mbedtls_md_setup(&ctx, mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), 1);
  mbedtls_md_hmac_starts(&ctx, (const uint8_t*)key, strlen(key));
  mbedtls_md_hmac_update(&ctx, (const uint8_t*)message.c_str(), message.length());
  mbedtls_md_hmac_finish(&ctx, hmacOut);
  mbedtls_md_free(&ctx);
  return bytesToHex(hmacOut, 32);
}

// Dekripsi AES-128-CBC dengan PKCS5/PKCS7 unpadding
bool decryptAes128Cbc(const String& ivB64, const String& cipherB64, String& plainOut) {
  uint8_t iv[16];
  size_t ivLen = 0;
  if (mbedtls_base64_decode(iv, sizeof(iv), &ivLen, (const uint8_t*)ivB64.c_str(), ivB64.length()) != 0 || ivLen != 16) {
    return false;
  }

  uint8_t cipherBuf[256];
  size_t cipherLen = 0;
  if (mbedtls_base64_decode(cipherBuf, sizeof(cipherBuf), &cipherLen, (const uint8_t*)cipherB64.c_str(), cipherB64.length()) != 0) {
    return false;
  }
  if (cipherLen == 0 || cipherLen % 16 != 0) return false;

  uint8_t plainBuf[256];
  mbedtls_aes_context aes;
  mbedtls_aes_init(&aes);
  mbedtls_aes_setkey_dec(&aes, (const uint8_t*)AES_SECRET_KEY, 128);
  int rc = mbedtls_aes_crypt_cbc(&aes, MBEDTLS_AES_DECRYPT, cipherLen, iv, cipherBuf, plainBuf);
  mbedtls_aes_free(&aes);
  if (rc != 0) return false;

  uint8_t pad = plainBuf[cipherLen - 1];
  if (pad == 0 || pad > 16 || pad > cipherLen) return false;
  for (size_t i = cipherLen - pad; i < cipherLen; i++) {
    if (plainBuf[i] != pad) return false;
  }

  size_t actualLen = cipherLen - pad;
  plainBuf[actualLen] = '\0';
  plainOut = String((char*)plainBuf);
  return true;
}

void publishStatusAck(const String& statusCode, const String& nonce) {
  StaticJsonDocument<256> doc;
  doc["device_id"] = DEVICE_ID;
  doc["engine_state"] = engineState;
  doc["relay_pin"] = PIN_RELAY;
  doc["status"] = statusCode;
  doc["nonce"] = nonce;
  doc["vibration_raw"] = analogRead(PIN_SW420_ANA);
  String payload;
  serializeJson(doc, payload);
  mqttClient.publish(MQTT_TOPIC_STATUS, payload.c_str());
}

void handleMqttMessage(char* topic, byte* payload, unsigned int length) {
  String raw;
  raw.reserve(length);
  for (unsigned int i = 0; i < length; i++) raw += (char)payload[i];

  StaticJsonDocument<512> packet;
  if (deserializeJson(packet, raw) != DeserializationError::Ok) {
    Serial.println("[ERR] JSON packet malformed");
    return;
  }

  String ivB64 = packet["iv"] | "";
  String cipherB64 = packet["ciphertext"] | "";
  String receivedHmac = packet["hmac"] | "";

  // 1. Verifikasi HMAC-SHA-256 (Encrypt-then-MAC)
  String expectedHmac = computeHmacSha256(ivB64 + ":" + cipherB64, HMAC_SECRET_KEY);
  if (!secureCompare(expectedHmac, receivedHmac)) {
    Serial.println("[SEC] INVALID_HMAC - Paket ditolak!");
    publishStatusAck("INVALID_HMAC", "");
    return;
  }

  // 2. Dekripsi AES-128-CBC
  String plainJson;
  if (!decryptAes128Cbc(ivB64, cipherB64, plainJson)) {
    Serial.println("[SEC] AES_DECRYPT_FAILED");
    return;
  }

  StaticJsonDocument<256> cmdDoc;
  if (deserializeJson(cmdDoc, plainJson) != DeserializationError::Ok) {
    Serial.println("[ERR] Decrypted command JSON invalid");
    return;
  }

  String pin = cmdDoc["pin"] | "";
  String command = cmdDoc["command"] | "";
  String nonce = cmdDoc["nonce"] | "";

  if (pin != VEHICLE_PIN) {
    Serial.println("[SEC] INVALID_PIN");
    publishStatusAck("INVALID_PIN", nonce);
    return;
  }

  // 3. Cek Nonce (Anti Replay Attack)
  if (nonce.length() < 6 || isNonceUsed(nonce)) {
    Serial.println("[SEC] REPLAY_BLOCKED - Nonce duplikat!");
    publishStatusAck("REPLAY_BLOCKED", nonce);
    return;
  }
  recordNonce(nonce);

  // 4. Eksekusi Aktuator Relay pada GPIO 26
  if (command == "ENGINE_KILL") {
    digitalWrite(PIN_RELAY, LOW);
    digitalWrite(PIN_ALARM_LED, HIGH);
    engineState = "MATI";
    Serial.println("[ACT] ENGINE_KILL -> GPIO 26 LOW (Mesin MATI)");
    publishStatusAck("EXECUTED", nonce);
  } else if (command == "ENGINE_START") {
    digitalWrite(PIN_RELAY, HIGH);
    digitalWrite(PIN_ALARM_LED, LOW);
    engineState = "NYALA";
    Serial.println("[ACT] ENGINE_START -> GPIO 26 HIGH (Mesin NYALA)");
    publishStatusAck("EXECUTED", nonce);
  }
}

void sendTelemetryHttp(int vibeRaw, bool vibeDetected) {
  if (WiFi.status() != WL_CONNECTED) return;

  HTTPClient http;
  http.setTimeout(5000);
  http.begin(BACKEND_TELEMETRY_URL);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Id", DEVICE_ID);
  http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);

  StaticJsonDocument<320> body;
  eventCounter++;
  body["event_id"] = String(DEVICE_ID) + "-" + String(millis()) + "-" + String(eventCounter);
  body["vibration_raw"] = vibeRaw;
  body["vibration_detected"] = vibeDetected;
  body["battery_mv"] = 3950;
  body["rssi_dbm"] = WiFi.RSSI();
  body["latitude"] = -7.6469;
  body["longitude"] = 112.9075;
  body["engine_state"] = engineState;
  body["recorded_at"] = "2026-12-13T08:30:00Z";

  String jsonBody;
  serializeJson(body, jsonBody);
  int httpCode = http.POST(jsonBody);
  Serial.printf("[HTTP] POST telemetry -> status %d\n", httpCode);
  http.end();
}

void connectWifiAndMqtt() {
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    Serial.print("[WIFI] Connecting");
    while (WiFi.status() != WL_CONNECTED) {
      delay(500);
      Serial.print(".");
    }
    Serial.println(" OK");
  }
  while (!mqttClient.connected()) {
    String clientId = String(DEVICE_ID) + "-" + String(random(1000, 9999));
    if (mqttClient.connect(clientId.c_str())) {
      mqttClient.subscribe(MQTT_TOPIC_CMD, 1); // QoS 1
      Serial.println("[MQTT] Subscribed QoS 1");
    } else {
      delay(2000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_RELAY, OUTPUT);
  pinMode(PIN_ALARM_LED, OUTPUT);
  pinMode(PIN_SW420_DIG, INPUT_PULLUP);
  digitalWrite(PIN_RELAY, HIGH); // Default mesin siap nyala
  digitalWrite(PIN_ALARM_LED, LOW);

  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
  mqttClient.setCallback(handleMqttMessage);
  connectWifiAndMqtt();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED || !mqttClient.connected()) {
    connectWifiAndMqtt();
  }
  mqttClient.loop();

  int vibeRaw = analogRead(PIN_SW420_ANA);
  bool digTrigger = (digitalRead(PIN_SW420_DIG) == LOW);
  bool vibeDetected = digTrigger || (vibeRaw >= VIBE_ALARM_THRESHOLD);

  unsigned long now = millis();
  bool valueChanged = (lastSentVibration < 0) || (abs(vibeRaw - lastSentVibration) >= VIBE_DELTA_THRESHOLD) || vibeDetected;
  bool heartbeatDue = (now - lastSendMs >= HEARTBEAT_INTERVAL_MS);

  // Teknik Optimasi IoT Soal 2: Send-on-Change + Interval Heartbeat lebih jarang
  if (valueChanged || heartbeatDue) {
    lastSentVibration = vibeRaw;
    lastSendMs = now;
    sendTelemetryHttp(vibeRaw, vibeDetected);
    publishStatusAck(vibeDetected ? "VIBRATION_ALERT" : "HEARTBEAT", "");
  }

  delay(200);
}
