// The Smart Lab portal's REAL bin API (HTTP/JSON, X-Device-Key header).
// Paths are in config.h. The ESP32 never touches the database.
//
//   heartbeat()         POST /api/access/heartbeat     registers / keeps the node online
//   scan(uid, delta)    POST /api/reusable/scan         -> action + LCD text (portal decides)
//   returnDone(...)     POST /api/reusable/complete     after a RETURN lid cycle
//   nextCommand()       GET  /api/access/commands/next  OPEN_LID for a portal checkout
//   commandStatus(...)  POST /api/access/commands/{id}/progress
// Extra fields (local verification, RFID lists) are sent along; today's
// portal ignores fields it does not know, so they are forward-compatible
// and change nothing there.
#pragma once
#include <Arduino.h>

struct ScanReply {
  bool ok = false;            // HTTP 200 with a parsable reply
  int httpCode = -1;
  String action;              // OPEN_FOR_RETURN, CHECKOUT_OK, WRONG_ITEM, NOT_ALLOWED, UNKNOWN
  String lcd1, lcd2, assetTag, assetName, weightCheck;
};

struct CompleteReply {
  bool ok = false, recorded = false;
  int httpCode = -1;
  String lcd1, lcd2, weightCheck;
};

struct BinCommand {
  bool present = false;
  long id = -1;
  String command, intent, assetTag, assetName;
};

struct HeartbeatInfo {
  bool hx711, calibrated, pn532, lcd, reedFitted, servoCalibrated, servoLocked;
  int lidState;               // 0 unknown, 1 open, 2 closed
  const char *rfidStatus, *mode, *fault;
  float weightG;              // 0.9: settled grams now (NAN = not settled); the portal compares it with the records
};

class BackendClient {
 public:
  bool heartbeat(const HeartbeatInfo &h);
  ScanReply scan(const String &uid, float massDeltaG, const String &extraJson);
  CompleteReply returnDone(const String &uid, bool lidOpened, bool lidClosed,
                           float beforeG, float afterG, const String &extraJson);
  BinCommand nextCommand();
  void commandStatus(long id, const char *status, const char *step, const char *message, const char *uid = nullptr);
  // Checkout by weight: the bin weighed before and after (the portal decides).
  CompleteReply checkoutDone(long commandId, bool lidOpened, bool lidClosed, float beforeG, float afterG);
  // A settled change nobody requested (staff are alerted).
  // inRequest: a step while the lid is open for a request (shown only, no alarm). The reply holds the display's text.
  ScanReply weightChange(float deltaG, float massG, bool inRequest = false);
  // 0.13: the lid was opened (or closed again) by hand.
  ScanReply lidByHand(bool open, float beforeG, float nowG);
  bool reachable() const { return _lastOk; }
  int lastHttpCode() const { return _lastCode; }
  void newCycle() { _cycle = String(esp_random(), HEX) + String(millis(), HEX); }   // 0.10.6: one number per lid cycle, so a repeated result counts once
  // Any HTTP status counts as an answer; only "no answer" (code < 0) speaks against the link.
  uint8_t failsInRow() const { return _failsInRow; }
  uint8_t failsOfLast10() const { return __builtin_popcount(_history & 0x3FF); }
  void resetLink() { _failsInRow = 0; _history = 0; }

 private:
  // tries = 2 only for the records of a take / return. Repeated only when the connection was never made (code -1), so
  // the portal cannot get the same record twice.
  String request(const char *method, const String &path, const String &body, int *code, uint8_t tries = 1);
  String requestOnce(const char *method, const String &path, const String &body, int *code);
  String _cycle;              // number of this lid cycle (0.10.6); the portal answers a repeat with its first answer
  bool _lastOk = false;
  int _lastCode = -1;
  uint8_t _failsInRow = 0;
  uint16_t _history = 0;      // last requests, 1 = no answer
};
