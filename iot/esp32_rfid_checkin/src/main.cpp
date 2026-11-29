// BinSpa RFID check-in — ESP32 DevKit + RC522 (13.56 MHz).
// Đọc UID thẻ, gửi POST /api/iot/checkin kèm X-Device-Key, in kết quả ra Serial (115200).
// Vòng lặp không dùng delay dài: Wi-Fi, đọc thẻ và gửi lại đều theo millis().

#include <Arduino.h>
#include <SPI.h>
#include <MFRC522.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <ArduinoJson.h>
#include <time.h>

#include "config.h"

#if __has_include("secrets.h")
#include "secrets.h"
#define HAS_SECRETS 1
#else
#define HAS_SECRETS 0
#endif

static MFRC522 rfid(PIN_RFID_SS, PIN_RFID_RST);

// ------------------------------------------------------------------ state

static bool networkEnabled = false;      // false = chế độ chỉ test RFID (chưa có secrets.h)
static bool wifiWasConnected = false;
static unsigned long lastWifiAttemptMs = 0;
static unsigned long lastRfidPollMs = 0;
static unsigned long lastHealthCheckMs = 0;

static String lastUid;                    // thẻ gần nhất đã xử lý
static unsigned long lastUidSeenMs = 0;   // lần cuối còn thấy thẻ đó trên đầu đọc

struct PendingScan {
  bool active = false;
  String uid;
  uint8_t attempts = 0;
  unsigned long nextAttemptMs = 0;
};
static PendingScan pending;

// ------------------------------------------------------------------ helpers

static void printBanner() {
  Serial.println();
  Serial.println(F("================================="));
  Serial.println(F("BINSPA RFID CHECK-IN"));
  Serial.println(F("================================="));
  Serial.println();
}

static String formatUid(const MFRC522::Uid &uid) {
  String out;
  char part[3];
  for (byte i = 0; i < uid.size; i++) {
    snprintf(part, sizeof(part), "%02X", uid.uidByte[i]);
    if (i) out += ':';
    out += part;
  }
  return out;
}

static bool rc522Responding(byte *versionOut = nullptr) {
  byte version = rfid.PCD_ReadRegister(MFRC522::VersionReg);
  if (versionOut) *versionOut = version;
  return version != 0x00 && version != 0xFF;
}

static bool rc522Ok = false;

// PCD_Init + max antenna gain (reads weaker cards/keychains at a slightly larger distance).
static void resetRc522() {
  rfid.PCD_Init();
  rfid.PCD_SetAntennaGain(MFRC522::RxGain_max);
}

static void initRc522() {
  Serial.println(F("Initializing RC522..."));
  SPI.begin(PIN_RFID_SCK, PIN_RFID_MISO, PIN_RFID_MOSI, PIN_RFID_SS);
  resetRc522();
  byte version = 0;
  rc522Ok = rc522Responding(&version);
  if (rc522Ok) {
    Serial.printf("RC522 OK (firmware 0x%02X)\n", version);
  } else {
    Serial.printf("RC522 NOT FOUND (0x%02X) - check wiring/3.3V. Retrying every %us.\n",
                  version, RC522_RETRY_WHEN_DOWN_MS / 1000);
  }
}

static void checkRc522Health(unsigned long now) {
  unsigned long interval = rc522Ok ? RC522_HEALTH_INTERVAL_MS : RC522_RETRY_WHEN_DOWN_MS;
  if (now - lastHealthCheckMs < interval) return;
  lastHealthCheckMs = now;
  if (rc522Responding()) {
    if (!rc522Ok) {
      rc522Ok = true;
      Serial.println(F("RC522 OK (recovered). Please scan card."));
    }
    return;
  }
  if (rc522Ok) {
    rc522Ok = false;
    Serial.println(F("RC522 lost (not responding) - check wiring. Re-initializing..."));
  }
  resetRc522();
  if (rc522Responding()) {
    rc522Ok = true;
    Serial.println(F("RC522 OK (recovered). Please scan card."));
  }
}

// ------------------------------------------------------------------ Wi-Fi

static void startWifi() {
#if HAS_SECRETS
  lastWifiAttemptMs = millis();
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
#endif
}

#if HAS_SECRETS
static void connectWifiAtBoot() {
  Serial.println(F("Connecting WiFi..."));
  Serial.printf("SSID: %s\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  startWifi();
  unsigned long started = millis();
  unsigned long lastDot = started;
  while (WiFi.status() != WL_CONNECTED && millis() - started < WIFI_CONNECT_TIMEOUT_MS) {
    if (millis() - lastDot >= 500) { Serial.print('.'); lastDot = millis(); }
    delay(10);  // nhường CPU cho Wi-Fi stack; tổng thời gian chờ bị giới hạn bởi timeout
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    wifiWasConnected = true;
    Serial.println(F("WiFi connected"));
    Serial.print(F("IP: "));
    Serial.println(WiFi.localIP());
  } else {
    Serial.println(F("WiFi not connected yet (timeout). Will retry in background."));
  }
}
#endif

static void maintainWifi(unsigned long now) {
  if (!networkEnabled) return;
  bool connected = WiFi.status() == WL_CONNECTED;
  if (connected && !wifiWasConnected) {
    wifiWasConnected = true;
    Serial.print(F("WiFi connected, IP: "));
    Serial.println(WiFi.localIP());
  } else if (!connected && wifiWasConnected) {
    wifiWasConnected = false;
    Serial.println(F("WiFi lost. Reconnecting..."));
    startWifi();
  } else if (!connected && now - lastWifiAttemptMs >= WIFI_RETRY_INTERVAL_MS) {
    Serial.println(F("WiFi reconnecting..."));
    startWifi();
  }
}

// ------------------------------------------------------------------ HTTP

enum class ApiResult { Done, Retry };

#if HAS_SECRETS
static bool isHttps() { return strncmp(API_BASE_URL, "https://", 8) == 0; }

// Gửi một request; trả HTTP code (<0 = lỗi kết nối) và body (giới hạn MAX_RESPONSE_BYTES).
static int httpRequest(const char *method, const String &path, const String &body, String &response) {
  WiFiClient plainClient;
  WiFiClientSecure secureClient;
  WiFiClient *client = &plainClient;
  if (isHttps()) {
#ifdef API_ROOT_CA
    if (time(nullptr) < 1700000000) {
      Serial.println(F("HTTPS waiting for NTP clock. Will retry."));
      return -11;
    }
    secureClient.setCACert(API_ROOT_CA);
#else
    Serial.println(F("HTTPS requires API_ROOT_CA in secrets.h."));
    return -11;
#endif
    client = &secureClient;
  }
  HTTPClient http;
  http.setConnectTimeout(HTTP_CONNECT_TIMEOUT_MS);
  http.setTimeout(HTTP_TIMEOUT_MS);
  http.setReuse(false);
  if (!http.begin(*client, String(API_BASE_URL) + path)) {
    return HTTPC_ERROR_CONNECTION_REFUSED;
  }
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Accept", "application/json");
  http.addHeader("X-Device-Id", DEVICE_ID);
  http.addHeader("X-Device-Key", DEVICE_API_KEY);
  int code = strcmp(method, "POST") == 0 ? http.POST(body) : http.GET();
  if (code > 0) {
    int size = http.getSize();  // -1 = không có Content-Length
    if (size > MAX_RESPONSE_BYTES) {
      response = "";
    } else {
      response = http.getString();
      if (response.length() > MAX_RESPONSE_BYTES) response = "";
    }
  }
  http.end();
  return code;
}

static void pingApi() {
  Serial.println(F("Checking API..."));
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println(F("API check skipped (no WiFi)"));
    return;
  }
  if (isHttps()) {
#ifndef API_ROOT_CA
    Serial.println(F("WARNING: HTTPS without API_ROOT_CA - certificate is NOT verified"));
#endif
  }
  String response;
  int code = httpRequest("GET", "/api/iot/ping", "", response);
  if (code == 200) Serial.println(F("API OK, device authorized"));
  else if (code == 401) Serial.println(F("API reachable but DEVICE UNAUTHORIZED - check DEVICE_ID / DEVICE_API_KEY"));
  else if (code == 503) Serial.println(F("API reachable but IoT disabled on server (IOT_DEVICE_KEYS empty)"));
  else if (code > 0) Serial.printf("API returned HTTP %d\n", code);
  else Serial.printf("API connection failed (%s)\n", HTTPClient::errorToString(code).c_str());
}
#endif

#if HAS_SECRETS
static void printResult(int httpCode, JsonDocument &doc) {
  const char *status = doc["status"] | "unknown";
  const char *message = doc["message"] | "";
  const char *customer = doc["customer"]["name"] | "";
  int appointmentId = doc["appointment"]["id"] | 0;
  const char *appointmentTime = doc["appointment"]["time"] | "";

  Serial.printf("HTTP %d\n", httpCode);
  if (strcmp(status, "checked_in") == 0) {
    Serial.println(F("CHECK-IN SUCCESS"));
  } else if (strcmp(status, "already_checked_in") == 0) {
    Serial.println(F("ALREADY CHECKED IN"));
  } else if (strcmp(status, "card_assigned") == 0) {
    Serial.println(F("CARD ASSIGNED"));
  } else {
    Serial.println(F("CHECK-IN FAILED"));
    Serial.printf("Reason: %s\n", status);
  }
  if (*customer) Serial.printf("Customer: %s\n", customer);
  if (appointmentId) Serial.printf("Appointment: #%d %s\n", appointmentId, appointmentTime);
  if (*message) Serial.printf("Message: %s\n", message);
}
#endif

// Một lần gửi check-in. Retry chỉ khi lỗi mạng/timeout/5xx (backend idempotent nên gửi lại an toàn).
static ApiResult sendCheckin(const String &uid) {
#if HAS_SECRETS
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println(F("WiFi not connected"));
    return ApiResult::Retry;
  }
  JsonDocument request;
  request["uid"] = uid;
  request["device_id"] = DEVICE_ID;
  String body;
  serializeJson(request, body);

  Serial.println(F("Sending to API..."));
  String response;
  int code = httpRequest("POST", "/api/iot/checkin", body, response);
  if (code <= 0) {
    Serial.printf("API connection failed (%s)\n", HTTPClient::errorToString(code).c_str());
    return ApiResult::Retry;
  }

  JsonDocument doc;
  DeserializationError error = deserializeJson(doc, response);
  if (error || !doc.is<JsonObject>() || !doc["status"].is<const char *>()) {
    Serial.printf("HTTP %d\n", code);
    Serial.printf("Invalid JSON response from server (%s)\n", error ? error.c_str() : "missing status");
    return (code >= 500 && code != 503) ? ApiResult::Retry : ApiResult::Done;
  }
  if (code >= 500 && code != 503) {
    printResult(code, doc);
    return ApiResult::Retry;
  }
  printResult(code, doc);
  return ApiResult::Done;
#else
  (void)uid;
  return ApiResult::Done;
#endif
}

static void processPending(unsigned long now) {
  if (!pending.active || (long)(now - pending.nextAttemptMs) < 0) return;
  pending.attempts++;
  if (pending.attempts > 1) Serial.printf("Retry %u/%u for %s\n", pending.attempts - 1, API_MAX_ATTEMPTS - 1, pending.uid.c_str());
  ApiResult result = sendCheckin(pending.uid);
  if (result == ApiResult::Retry && pending.attempts < API_MAX_ATTEMPTS) {
    pending.nextAttemptMs = millis() + (unsigned long)API_RETRY_BASE_MS * pending.attempts;
    return;
  }
  if (result == ApiResult::Retry) {
    Serial.println(F("CHECK-IN FAILED"));
    Serial.println(F("Reason: API connection failed"));
  }
  pending.active = false;
  Serial.println();
  Serial.println(F("Please scan card."));
}

// ------------------------------------------------------------------ RFID

static void handleCard(const String &uid, unsigned long now) {
  bool sameCard = uid == lastUid;
  bool cooledDown = now - lastUidSeenMs >= SAME_CARD_COOLDOWN_MS;
  lastUidSeenMs = now;  // thẻ còn nằm trên đầu đọc thì cooldown tiếp tục được gia hạn
  if (sameCard && !cooledDown) return;
  lastUid = uid;

  Serial.println();
  Serial.println(F("RFID detected"));
  Serial.printf("UID: %s\n", uid.c_str());

  if (!networkEnabled) {
    Serial.println(F("(RFID-only test mode: no secrets.h, nothing sent)"));
    return;
  }
  if (pending.active && pending.uid != uid) {
    Serial.printf("Previous scan %s dropped (new card scanned)\n", pending.uid.c_str());
  }
  pending.active = true;
  pending.uid = uid;
  pending.attempts = 0;
  pending.nextAttemptMs = now;
}

static void pollRfid(unsigned long now) {
  if (now - lastRfidPollMs < RFID_POLL_INTERVAL_MS) return;
  lastRfidPollMs = now;
  if (!rc522Ok) return;  // no garbage reads while the reader is disconnected
  if (!rfid.PICC_IsNewCardPresent() || !rfid.PICC_ReadCardSerial()) return;
  String uid = formatUid(rfid.uid);
  rfid.PICC_HaltA();
  rfid.PCD_StopCrypto1();
  if (uid.length()) handleCard(uid, now);
}

// ------------------------------------------------------------------ Arduino

void setup() {
  Serial.begin(SERIAL_BAUD);
  unsigned long started = millis();
  while (!Serial && millis() - started < 2000) delay(10);
  printBanner();

  initRc522();
  Serial.println();

#if HAS_SECRETS
  networkEnabled = true;
  Serial.printf("Device: %s\n", DEVICE_ID);
  Serial.printf("API: %s\n", API_BASE_URL);
  connectWifiAtBoot();
#ifdef API_ROOT_CA
  if (isHttps()) configTime(0, 0, "time.cloudflare.com", "pool.ntp.org", "time.google.com");
#endif
  pingApi();
#else
  Serial.println(F("include/secrets.h not found -> RFID-only test mode (no WiFi/API)."));
  Serial.println(F("Copy include/secrets.example.h to include/secrets.h to enable check-in."));
#endif

  Serial.println();
  Serial.println(F("Ready."));
  Serial.println(F("Please scan card."));
}

void loop() {
  unsigned long now = millis();
  maintainWifi(now);
  pollRfid(now);
  processPending(millis());
  checkRc522Health(millis());
  delay(1);  // nhường CPU, không chặn vòng lặp
}
