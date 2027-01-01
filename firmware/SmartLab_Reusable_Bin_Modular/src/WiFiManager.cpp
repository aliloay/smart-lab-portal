#include "WiFiManager.h"
#include <WiFi.h>
#include <esp_wifi.h>
#include "config.h"
#include "secrets.h"
#include "Log.h"

void WiFiManager::begin() {
  WiFi.mode(WIFI_STA);
  // 2026-11-17 lab: modem sleep made every report 100-300 ms slow and lost packets (ping: bins 144-161 ms / 10-50 % loss,
  // master + environment node, which already disable it, 13-14 ms / 0 %). Mains-powered node: keep the radio awake.
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
#if USE_STATIC_IP
  WiFi.config(IPAddress(STATIC_IP[0], STATIC_IP[1], STATIC_IP[2], STATIC_IP[3]),
              IPAddress(GATEWAY_IP[0], GATEWAY_IP[1], GATEWAY_IP[2], GATEWAY_IP[3]),
              IPAddress(SUBNET_MASK[0], SUBNET_MASK[1], SUBNET_MASK[2], SUBNET_MASK[3]));
#endif
  LOG("WIFI", "Connecting to \"%s\"...", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  setTx(_tx);
  _lastTryMs = millis();
}

void WiFiManager::setTx(int8_t quarterDbm) {
  _tx = quarterDbm;
  esp_err_t e = esp_wifi_set_max_tx_power(quarterDbm);
  int8_t now = 0;
  esp_wifi_get_max_tx_power(&now);
  LOG("WIFI", "Sending power %.1f dBm (asked %.1f, %s)", now / 4.0f, quarterDbm / 4.0f, esp_err_to_name(e));
}

void WiFiManager::renew(const char *why) {
  _renewals++;
  _lastRenewMs = millis();
  LOG("WIFI", "Renewing the connection (#%lu): %s", (unsigned long)_renewals, why);
  WiFi.disconnect(true);                     // true = radio off, so the driver starts fresh
  delay(100);
  begin();
}

bool WiFiManager::renewIfStale(uint8_t failsInRow, uint8_t failsOfLast10) {
  if (!connected() || (failsInRow < LINK_FAILS_IN_ROW && failsOfLast10 < LINK_FAILS_OF_10)) return false;
  if (_renewGapMs && millis() - _lastRenewMs < _renewGapMs) return false;
  _renewGapMs = _renewGapMs ? min(_renewGapMs * 2, LINK_RENEW_MAX_MS) : LINK_RENEW_FIRST_MS;
  char why[56];
  snprintf(why, sizeof why, "%u failed in a row, %u of the last 10", failsInRow, failsOfLast10);
  renew(why);
  return true;
}

bool WiFiManager::connected() const { return WiFi.status() == WL_CONNECTED; }

void WiFiManager::update() {
  bool now = connected();
  if (now != _was) {
    _was = now;
    if (now) LOG("WIFI", "Connected: %s, RSSI %d dBm", WiFi.localIP().toString().c_str(), (int)WiFi.RSSI());
    else LOG("WIFI", "Disconnected");
  }
  if (!now && millis() - _lastTryMs >= WIFI_RETRY_MS) {
    _lastTryMs = millis();
    LOG("WIFI", "Retrying...");
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    WiFi.setSleep(false);
  }
}

void WiFiManager::printStatus() {
  if (connected()) LOG("WIFI", "Connected to \"%s\" as %s, RSSI %d dBm", WIFI_SSID,
                       WiFi.localIP().toString().c_str(), (int)WiFi.RSSI());
  else LOG("WIFI", "Not connected (status %d)", (int)WiFi.status());
  LOG("WIFI", "Renewals since start: %lu | channel %d | sending power %.1f dBm", (unsigned long)_renewals, (int)WiFi.channel(), _tx / 4.0f);
}
