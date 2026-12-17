#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClient.h>

#include "../arduino_secrets.h"

namespace {
constexpr unsigned long HEARTBEAT_INTERVAL_MS = 30000;
constexpr unsigned long WIFI_RETRY_INTERVAL_MS = 10000;
constexpr char DEVICE_ID[] = "esp32-devkit-v1";
constexpr char FIRMWARE_VERSION[] = "1.0.0";

unsigned long lastHeartbeatMs = 0;
unsigned long lastWiFiAttemptMs = 0;
bool heartbeatSent = false;
bool wasConnected = false;

String heartbeatUrl() {
  String baseUrl = ULTRON_SERVER_URL;
  while (baseUrl.endsWith("/")) {
    baseUrl.remove(baseUrl.length() - 1);
  }
  return baseUrl + "/api/devices/esp32/heartbeat";
}

void connectWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWiFiAttemptMs = millis();
  Serial.println("Connecting to configured Wi-Fi...");
}

void sendHeartbeat() {
  if (WiFi.status() != WL_CONNECTED) {
    return;
  }

  WiFiClient client;
  HTTPClient http;
  http.setConnectTimeout(3000);
  http.setTimeout(3000);

  if (!http.begin(client, heartbeatUrl())) {
    Serial.println("Could not initialize heartbeat request.");
    return;
  }

  http.addHeader("Content-Type", "application/json");
  http.addHeader(
      "Authorization",
      String("Bearer ") + ESP32_API_TOKEN
  );

  const String payload =
      String("{\"device_id\":\"") + DEVICE_ID +
      "\",\"firmware_version\":\"" + FIRMWARE_VERSION +
      "\",\"uptime_ms\":" + String(millis()) +
      ",\"wifi_rssi_dbm\":" + String(WiFi.RSSI()) +
      ",\"free_heap_bytes\":" + String(ESP.getFreeHeap()) + "}";

  const int statusCode = http.POST(payload);
  if (statusCode >= 200 && statusCode < 300) {
    Serial.printf("Heartbeat accepted (HTTP %d).\n", statusCode);
  } else {
    Serial.printf("Heartbeat failed (HTTP %d).\n", statusCode);
  }
  http.end();
}
}  // namespace

void setup() {
  Serial.begin(115200);
  connectWiFi();
}

void loop() {
  const unsigned long now = millis();

  if (WiFi.status() != WL_CONNECTED) {
    if (wasConnected) {
      Serial.println("Wi-Fi connection lost.");
      wasConnected = false;
    }
    if (now - lastWiFiAttemptMs >= WIFI_RETRY_INTERVAL_MS) {
      lastWiFiAttemptMs = now;
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
      Serial.println("Retrying Wi-Fi connection...");
    }
    delay(50);
    return;
  }

  if (!wasConnected) {
    wasConnected = true;
    Serial.printf("Wi-Fi connected. IP: %s\n", WiFi.localIP().toString().c_str());
  }

  if (!heartbeatSent || now - lastHeartbeatMs >= HEARTBEAT_INTERVAL_MS) {
    lastHeartbeatMs = now;
    heartbeatSent = true;
    sendHeartbeat();
  }

  delay(50);
}
