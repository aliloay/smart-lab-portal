#include "HardwareTests.h"
#include "config.h"
#include "Log.h"
#include "LoadCellManager.h"
#include "DisplayManager.h"
#include "NFCManager.h"
#include "ServoManager.h"
#include "LidSensorManager.h"
#include "RFIDManager.h"
#include "WiFiManager.h"
#include "FaultManager.h"
#include "Verification.h"

// ------------------------------------------------------------- commands --
void SerialCommands::printHelp() {
  Serial.println(F(
    "\nCommands (115200 baud, line ending: Newline):\n"
    "  help | status | i2c | selftest | fault | fault clear | reboot | wifi renew | wifi tx <8..80>\n"
    "  LOAD CELL : tare | cal <grams> | show | watch on|off | calclear\n"
    "              hxprobe | hxreset | rawlog [n] | gain 64|128\n"
    "  LCD       : lcd <text>\n"
    "  NFC       : nfc\n"
    "  SERVO     : servo angle <n> | servo center | servo stop | servo status\n"
    "              servo set idle <n> | servo set open <n> | servo set time <ms> | servo set closetime <ms> | servo set relax <deg>   (saved)\n"
    "              servo open | servo close   (use the saved angles)\n"
    "              servo clear   (unlock after a lid fault)\n"
    "  REED      : reed\n"
    "  RFID      : rfid scan | rfid status\n"));
}

void SerialCommands::update() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') { if (_buf.length() < 64) _buf += c; continue; }
    String line = _buf;
    _buf = "";
    line.trim();
    if (line.length()) run(line);
  }
}

void SerialCommands::run(String line) {
  String l = line;
  l.toLowerCase();
  if (l == "help" || l == "?") { printHelp(); return; }
  if (l == "status") {
    _p.scale.printStatus(); _p.nfc.printStatus(); _p.servo.printStatus(); _p.lid.printStatus();
    _p.rfid.printStatus();
    if (_p.lcd.available()) LOG("LCD", "LCD at 0x%02X", _p.lcd.address()); else LOG("LCD", "no LCD");
#if BIN_MODE == FULL_SYSTEM_MODE
    _p.wifi.printStatus();
#endif
    LOG("SYSTEM", "Faults: %s | uptime %lu s | free heap %u", _p.faults.describe().c_str(),
        (unsigned long)(millis() / 1000), (unsigned)ESP.getFreeHeap());
    if (_tx) _tx->printStatus();
    return;
  }
  if (l.startsWith("wifi tx ")) { int q = l.substring(8).toInt(); if (q >= 8 && q <= 80) _p.wifi.setTx((int8_t)q); return; }
  if (l == "wifi renew") { _p.wifi.renew("asked over USB"); return; }
  if (l == "i2c") { i2cScan(true); return; }
  if (l == "selftest") { runVerificationSelfTest(); return; }
  if (l == "fault") { LOG("SYSTEM", "Faults: %s", _p.faults.describe().c_str()); return; }
  if (l == "fault clear") {
    _p.faults.clear(FAULT_LID_OPEN_TIMEOUT); _p.faults.clear(FAULT_LID_CLOSE_TIMEOUT);
    _p.servo.clearLockout(); return;
  }
  if (l == "reboot") { LOG("SYSTEM", "Rebooting"); delay(100); ESP.restart(); }

  // load cell
  if (l == "tare") { _p.scale.tare(); return; }
  if (l.startsWith("cal ")) { _p.scale.calibrate(l.substring(4).toFloat()); return; }
  if (l == "show") { _p.scale.printStatus(); return; }
  if (l == "watch on") { watchScale = true; return; }
  if (l == "watch off") { watchScale = false; return; }
  if (l == "calclear") { _p.scale.clearCalibration(); return; }
  if (l == "hxreset") { _p.scale.hxReset(); return; }
  if (l.startsWith("gain ")) { _p.scale.setGain((uint8_t)l.substring(5).toInt()); return; }
  if (l.startsWith("rawlog")) { int n = l.substring(6).toInt(); _p.scale.rawLog(n > 0 && n <= 100 ? n : 30); return; }
  if (l == "hxprobe") {
    // Wiring check without the library. A powered HX711 pulls DOUT LOW when a
    // reading is ready - but only while PD_SCK is LOW (PD_SCK held HIGH for
    // >60 us powers it down), so the clock line is always kept LOW here.
    auto lowShare = [](uint8_t pin) {
      uint32_t low = 0, n = 0, t0 = millis();
      while (millis() - t0 < 700) { low += digitalRead(pin) == LOW; n++; delayMicroseconds(200); }
      return (float)low * 100.0f / n;
    };
    _p.scale.pauseReader(true);
    // A: as wired in config - SCK driven LOW, watch DT.
    pinMode(PIN_HX711_SCK, OUTPUT); digitalWrite(PIN_HX711_SCK, LOW);
    pinMode(PIN_HX711_DT, INPUT_PULLUP);
    delay(200);
    float a = lowShare(PIN_HX711_DT);
    // B: in case DT/SCK are swapped - GPIO32 gently pulled DOWN (no output
    // fighting the HX711), watch GPIO33 with a pull-up.
    pinMode(PIN_HX711_DT, INPUT_PULLDOWN);
    pinMode(PIN_HX711_SCK, INPUT_PULLUP);
    delay(200);
    float b = lowShare(PIN_HX711_SCK);
    // C: is DT DRIVEN at all? SCK LOW again, DT with a pull-DOWN. A working
    // HX711 drives DOUT (HIGH while busy, LOW when ready); a line nobody
    // drives just follows the pull resistor (HIGH with A's pull-up, LOW here).
    pinMode(PIN_HX711_SCK, OUTPUT); digitalWrite(PIN_HX711_SCK, LOW);
    pinMode(PIN_HX711_DT, INPUT_PULLDOWN);
    delay(200);
    float c = lowShare(PIN_HX711_DT);
    // D: does DT simply follow SCK (solder bridge DT-SCK) or stay LOW (DT-GND)?
    pinMode(PIN_HX711_DT, INPUT_PULLUP);
    uint32_t follow = 0, stuckLow = 0;
    for (int i = 0; i < 20; i++) {
      digitalWrite(PIN_HX711_SCK, HIGH); delayMicroseconds(5);      // short: no power-down
      int hi = digitalRead(PIN_HX711_DT);
      digitalWrite(PIN_HX711_SCK, LOW); delayMicroseconds(5);
      int lo = digitalRead(PIN_HX711_DT);
      follow += (hi == HIGH && lo == LOW);
      stuckLow += (hi == LOW && lo == LOW);
      delay(2);
    }
    // back to normal
    pinMode(PIN_HX711_DT, INPUT_PULLUP);
    _p.scale.pauseReader(false);
    LOG("LOADCELL", "hxprobe D (SCK pulsed 20x): DT followed SCK %lu/20, stayed LOW %lu/20",
        (unsigned long)follow, (unsigned long)stuckLow);
    if (follow >= 18) LOG("LOADCELL", "-> DT copies SCK: DT and SCK are SHORTED together (solder bridge between those pins)");
    else if (stuckLow >= 18 && a > 95) LOG("LOADCELL", "-> DT held LOW all the time: DT shorted to GND (solder bridge), or the HX711 output is stuck");
    LOG("LOADCELL", "hxprobe C (DT pull-DOWN):   DT GPIO%u LOW %.1f%% of the time", PIN_HX711_DT, c);
    if (a < 5 && c > 95) LOG("LOADCELL", "-> DT follows the pull resistor both ways: NOTHING drives it (HX711 DOUT not reaching GPIO%u, or the chip is not running)", PIN_HX711_DT);
    if (a < 5 && c < 5) LOG("LOADCELL", "-> DT is actively HIGH: the HX711 drives it but never has a reading ready (powered down / not converting)");
    LOG("LOADCELL", "hxprobe A (SCK=GPIO%u LOW): DT GPIO%u LOW %.1f%% of the time", PIN_HX711_SCK, PIN_HX711_DT, a);
    LOG("LOADCELL", "hxprobe B (swap test):      GPIO%u LOW %.1f%% of the time", PIN_HX711_SCK, b);
    if (a > 5) LOG("LOADCELL", "-> the HX711 answers on DT=GPIO%u (wiring as configured)", PIN_HX711_DT);
    else if (b > 5) LOG("LOADCELL", "-> the HX711 answers only with the pins SWAPPED: DT is on GPIO%u", PIN_HX711_SCK);
    else LOG("LOADCELL", "-> no answer either way: no 3.3 V/GND at the HX711, a loose wire, or another GPIO");
    return;
  }

  // lcd
  if (l.startsWith("lcd ")) {
    if (!_p.lcd.available()) { LOG("LCD", "no LCD"); return; }
    String t = line.substring(4);
    _p.lcd.show(t.substring(0, 16), t.length() > 16 ? t.substring(16, 32) : String(""));
    LOG("LCD", "Shown: \"%s\"", t.c_str());
    return;
  }

  if (l == "nfc") { _p.nfc.printStatus(); return; }
  if (l == "reed") { _p.lid.printStatus(); return; }
  if (l == "rfid status") { _p.rfid.printStatus(); return; }
  if (l == "rfid scan") {
    if (!_p.rfid.startInventory()) LOG("RFID", "Not started: %s", rfidStatusName(_p.rfid.status()));
    return;
  }

  // servo (moves only on these commands)
  if (l.startsWith("servo")) {
    String a = l.substring(5); a.trim();
    if (a == "status") { _p.servo.printStatus(); return; }
    if (a == "stop") { _p.servo.stop(); return; }
    if (a == "center") { _p.servo.manualAngle(90); return; }
    if (a == "clear") { _p.servo.clearLockout(); _p.faults.clear(FAULT_LID_OPEN_TIMEOUT); return; }
    if (a == "open") { if (!_p.servo.open() && !_p.servo.calibrated()) LOG("SERVO", "Use 'servo angle <n>' to find the angles, then 'servo set ...'"); return; }
    if (a == "close" || a == "release") { _p.servo.release(); return; }
    if (a.startsWith("angle ")) { _p.servo.manualAngle(a.substring(6).toInt()); return; }
    if (a.startsWith("set idle ")) { _p.servo.setIdleAngle(a.substring(9).toInt()); return; }
    if (a.startsWith("set relax ")) { _p.servo.setRelax(a.substring(10).toInt()); return; }
    if (a.startsWith("set closetime ")) { _p.servo.setCloseMs(a.substring(14).toInt()); return; }
    if (a.startsWith("set time ")) { _p.servo.setOpenMs(a.substring(9).toInt()); return; }
    if (a.startsWith("set open ")) { _p.servo.setOpenAngle(a.substring(9).toInt()); return; }
  }
  LOG("SYSTEM", "Unknown command \"%s\" - type help", line.c_str());
}

// ---------------------------------------------------------------- tests --
void HardwareTests::begin() {
  LOG("SYSTEM", "HARDWARE_TEST_MODE - enabled tests:%s%s%s%s%s%s",
#ifdef ENABLE_LOAD_CELL_TEST
      " LOAD_CELL",
#else
      "",
#endif
#ifdef ENABLE_LCD_TEST
      " LCD",
#else
      "",
#endif
#ifdef ENABLE_NFC_TEST
      " NFC",
#else
      "",
#endif
#ifdef ENABLE_SERVO_TEST
      " SERVO",
#else
      "",
#endif
#ifdef ENABLE_REED_TEST
      " REED",
#else
      "",
#endif
#ifdef ENABLE_RFID_TEST
      " RFID"
#else
      ""
#endif
  );
  LOG("SYSTEM", "Wi-Fi and the portal are OFF in this mode. The servo moves only on a servo command.");
  _cmd.printHelp();
}

void HardwareTests::update() {
  uint32_t now = millis();
#ifdef ENABLE_LOAD_CELL_TEST
  WeightState kind; float d;
  if (_p.scale.takeChange(&kind, &d)) { /* logged by the manager */ }
  if (_cmd.watchScale && now - _lastScaleMs >= 500) {
    _lastScaleMs = now;
    if (!_p.scale.available()) LOG("LOADCELL", "HX711 not responding");
    else if (!_p.scale.calibrated()) LOG("LOADCELL", "raw %.0f (not calibrated)", _p.scale.raw());
    else LOG("LOADCELL", "raw %.0f | %.1f g | %.3f kg | spread %.1f g | %s", _p.scale.raw(), _p.scale.grams(),
             _p.scale.kilograms(), _p.scale.spreadGrams(), weightStateName(_p.scale.state()));
  }
#endif
#ifdef ENABLE_LCD_TEST
  if (_p.lcd.available() && now - _lastLcdMs >= 500 && !(_nfcShown && (int32_t)(now - _nfcShownMs) < (int32_t)NFC_LCD_HOLD_MS)) {
    _lastLcdMs = now;
    char l1[17], l2[17];
  #ifdef ENABLE_LOAD_CELL_TEST
    // The scale on the LCD: grams once calibrated, raw counts before.
    if (!_p.scale.available()) { snprintf(l1, sizeof(l1), "HX711 NO ANSWER"); snprintf(l2, sizeof(l2), "check DT/SCK"); }
    else if (_p.scale.calibrated()) {
      snprintf(l1, sizeof(l1), "%9.1f g", _p.scale.grams());
      // How steady it is: the spread of the last readings, in grams.
      if (_p.scale.overloaded()) snprintf(l2, sizeof(l2), "OVER 1kg-REMOVE!");
      else snprintf(l2, sizeof(l2), "%s +-%.1fg", _p.scale.stable() ? "STABLE" : "moving", _p.scale.spreadGrams() / 2);
    } else {
      snprintf(l1, sizeof(l1), "raw %11.0f", _p.scale.raw());
      snprintf(l2, sizeof(l2), "not calibrated");
    }
  #else
    snprintf(l1, sizeof(l1), "LCD TEST OK");
    snprintf(l2, sizeof(l2), "0x%02X up %lus", _p.lcd.address(), (unsigned long)(now / 1000));
  #endif
    _p.lcd.show(l1, l2);                  // only a changed line is rewritten
  }
#endif
#ifdef ENABLE_NFC_TEST
  NfcScan s;
  if (_p.nfc.poll(&s)) {                  // logs UID, length and time
    const char *name = nullptr;
    for (const KnownTag &k : TEST_KNOWN_TAGS) if (s.uid == k.uid) name = k.name;
    // Line 1: the item, line 2: what the bin does with it.
    if (name) _p.lcd.show(name, "BIN OPENING!");
    else _p.lcd.show("UNKNOWN TAG", s.uid.substring(0, 16));
    _nfcShown = true;
    _nfcShownMs = millis();
  #ifdef ENABLE_SERVO_TEST
    // A known item opens the lid (saved angles only), then it closes by itself.
    if (name) {
      _lastName = name;
      if (!_p.servo.calibrated()) {
        LOG("SERVO", "Lid not moved: angles not saved yet ('servo set idle <n>', 'servo set open <n>')");
        _p.lcd.show(name, "LID NOT SET UP");
      } else if (_p.servo.open()) {
        _lidOpenedByScan = true;
        _lidOpenedMs = _scanMs = millis();
        _itemSeenMs = 0;
        _settledMs = 0;
        _lidSeenOpen = false;
        _weightBeforeG = _p.scale.grams();            // soft zero for this opening (memory only, no flash write)
        _nfcShownMs = millis() + LID_MAX_OPEN_MS; // keep the item on the LCD while the lid is open
        LOG("SERVO", "%s scanned: lid opening (weight before %.1f g)", name, _weightBeforeG);
      }
    }
  #endif
  }
#endif
#ifdef ENABLE_SERVO_TEST
  // No "stable" needed: the servo shakes the bin, so the scale may never settle
  // while the lid is open. A change of LID_ITEM_MIN_CHANGE_G lasting LID_CHANGE_HOLD_MS counts.
  bool changed = _lidOpenedByScan && !_itemSeenMs && !isnan(_weightBeforeG) &&
                 fabsf(_p.scale.grams() - _weightBeforeG) >= LID_ITEM_MIN_CHANGE_G;
  if (!changed) _changeSinceMs = 0;
  else if (!_changeSinceMs) _changeSinceMs = millis();
  if (changed && millis() - _changeSinceMs >= LID_CHANGE_HOLD_MS) {
    _itemSeenMs = millis();                       // item going in (or out); wait for it to settle
    _settledMs = 0;
    _lastDeltaG = NAN;
    LOG("SERVO", "Weight changing: waiting for it to settle");
  }
  // While the weight still moves (the scale averages its last readings), show the
  // amount live; once it has not moved for LID_SETTLE_MS, the hand time starts.
  if (_lidOpenedByScan && _itemSeenMs && !_settledMs) {
    float d = _p.scale.grams() - _weightBeforeG;
    if (isnan(_lastDeltaG) || fabsf(d - _lastDeltaG) >= LID_SETTLE_BAND_G) {
      _lastDeltaG = d;
      _lastMoveMs = millis();
      char l2[17];
      snprintf(l2, sizeof l2, "%s %+.1f g", d > 0 ? "IN" : "OUT", d);
      _p.lcd.show(_lastName, l2);
    } else if (millis() - _lastMoveMs >= LID_SETTLE_MS) {
      _settledMs = millis();
      LOG("SERVO", "Weight settled at %+.1f g: closing in %lu ms", _lastDeltaG, (unsigned long)LID_HAND_CLEAR_MS);
    }
  }
  // The 5 s start when the lid sensor sees OPEN (the servo needs time to get there),
  // not at the scan. Without a lid sensor reading, they run from the scan.
  if (_lidOpenedByScan && !_lidSeenOpen && _p.lid.state() == LidState::LID_OPEN) {
    _lidSeenOpen = true;
    _lidOpenedMs = millis();
    LOG("SERVO", "Lid sensor: OPEN after %lu ms", (unsigned long)(millis() - _scanMs));
  }
  bool handClear = _settledMs && millis() - _settledMs >= LID_HAND_CLEAR_MS;
  // Safety: never wait for ever - no change for 5 s, or a weight that never settles within 5 s.
  bool tooLong = !_itemSeenMs ? millis() - _lidOpenedMs >= LID_MAX_OPEN_MS
                              : !_settledMs && millis() - _itemSeenMs >= LID_MAX_OPEN_MS;
  bool neverOpened = _p.lid.fitted() && !_lidSeenOpen && !_itemSeenMs;
  if (_lidOpenedByScan && (handClear || tooLong)) {
    if (neverOpened) {
      LOG("SERVO", "Lid sensor never showed OPEN in %lu ms: closing", (unsigned long)LID_MAX_OPEN_MS);
      _p.lcd.show("LID DID NOT OPEN", "Check servo");
    } else if (!handClear) LOG("SERVO", "No weight change in %lu ms with the lid open: closing", (unsigned long)LID_MAX_OPEN_MS);
    _lidOpenedByScan = false;
    _p.servo.release();
    if (_itemSeenMs) {                            // keep the amount on screen while it closes
      char l2[17];
      snprintf(l2, sizeof l2, "CLOSING %+.1fg", _lastDeltaG);
      _p.lcd.show(_lastName, l2);
    } else _p.lcd.show(_lastName, "BIN CLOSING");
    _nfcShownMs = millis();                       // shown for NFC_LCD_HOLD_MS, then the weight again
    LOG("SERVO", "Lid closing");
  }
#endif
#ifdef ENABLE_REED_TEST
  if (now - _lastReedMs >= 1000) { _lastReedMs = now; LOG("REED", "%s", lidStateName(_p.lid.state())); }
#endif
#ifdef ENABLE_RFID_TEST
  if (_p.rfid.enabled() && !_p.rfid.busy() && now - _lastRfidMs >= 3000) { _lastRfidMs = now; _p.rfid.startInventory(); }
#endif
  (void)now;
}
