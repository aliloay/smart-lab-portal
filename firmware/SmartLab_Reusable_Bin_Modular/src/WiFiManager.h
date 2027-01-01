// Wi-Fi to the Smart_Lab router. Non-blocking: begin() starts connecting,
// update() retries every WIFI_RETRY_MS and logs every connect / drop.
#pragma once
#include <Arduino.h>
#include "config.h"

class WiFiManager {
 public:
  void begin();
  void update();
  bool connected() const;
  void printStatus();
  // 2026-12-29: the link can go bad while the status still says "connected" (-45 dBm, 15 of 40 pings lost; 0 of 60 after a
  // restart). Call it only while the bin is idle: with failsInRow >= LINK_FAILS_IN_ROW, or failsOfLast10 >= LINK_FAILS_OF_10,
  // the radio is switched off and on again. The pause between two renewals doubles up to LINK_RENEW_MAX_MS (portal down).
  bool renewIfStale(uint8_t failsInRow, uint8_t failsOfLast10);
  void linkWorks() { _renewGapMs = 0; }      // a request got an answer
  void renew(const char *why);
  uint32_t renewals() const { return _renewals; }
  // Sending power in quarter dBm (8..80; 78 = 19.5 dBm = the chip's full power). Lower power = smaller current peaks.
  void setTx(int8_t quarterDbm);
 private:
  uint32_t _lastTryMs = 0, _lastRenewMs = 0, _renewGapMs = 0, _renewals = 0;
  int8_t _tx = WIFI_TX_QUARTER_DBM;
  bool _was = false;
};
