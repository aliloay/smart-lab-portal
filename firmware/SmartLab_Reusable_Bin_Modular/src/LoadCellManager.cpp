#include "LoadCellManager.h"
#include <Preferences.h>
#include "config.h"
#include "Log.h"

static_assert(WEIGHT_SAMPLE_COUNT >= 2 && WEIGHT_SAMPLE_COUNT <= 32, "WEIGHT_SAMPLE_COUNT 2..32");

const char *weightStateName(WeightState s) {
  switch (s) {
    case WeightState::STABLE_READING:  return "STABLE_READING";
    case WeightState::WEIGHT_INCREASE: return "WEIGHT_INCREASE";
    case WeightState::WEIGHT_DECREASE: return "WEIGHT_DECREASE";
    default:                           return "NO_STABLE_READING";
  }
}

bool LoadCellManager::begin() {
  LOG("LOADCELL", "Initializing HX711 (DT=GPIO%u, SCK=GPIO%u)...", PIN_HX711_DT, PIN_HX711_SCK);
  // No reset in begin(): the library's reset ends in a read() that waits
  // FOREVER for the HX711 - with none connected the board would hang here
  // (seen on the bare ESP32, 2026-10-07). Reset only once it has answered.
  // fastProcessor = true: the library stretches each clock pulse by 1 us.
  // At the ESP32's speed the bare pulses are too short for the HX711 and the
  // bits come out wrong (seen: wandering values, then 0x400000 / -1 frozen).
  _hx.begin(PIN_HX711_DT, PIN_HX711_SCK, true, false);
  // With nothing connected, DT would float and read as random "samples".
  // Pulled up, a missing HX711 simply never reports ready.
  pinMode(PIN_HX711_DT, INPUT_PULLUP);
  load();
  _available = _hx.wait_ready_timeout(HX711_READY_TIMEOUT_MS, 5);
  if (_available) {
    _hx.reset();                          // safe now: a sample is ready
    _hx.set_gain(_gain == 64 ? HX711_CHANNEL_A_GAIN_64 : HX711_CHANNEL_A_GAIN_128, true);
  }
  if (!_available) {
    LOG("ERROR", "HX711 not responding (DT never went LOW in %lu ms): check VCC, GND, DT, SCK",
        (unsigned long)HX711_READY_TIMEOUT_MS);
    return false;
  }
  _lastSampleMs = millis();
  LOG("LOADCELL", "OK - HX711 answering (gain %u)", _gain);
  if (calibrated()) LOG("LOADCELL", "Calibration loaded: offset %ld, factor %.4f counts/g",
                        (long)_offset, _factor);
  else LOG("LOADCELL", "NOT calibrated: raw counts only (run: tare, then cal <grams>)");
  return true;
}

void LoadCellManager::update() {
  // Power-on zero: after BOOT_ZERO_AFTER_MS, a reading below BOOT_ZERO_MAX_G is
  // drift (reflash, moved bin) and becomes zero. A heavier reading means items
  // are inside - zeroing would hide them, so the saved zero is kept.
  if (!_bootZeroDone && millis() >= BOOT_ZERO_AFTER_MS && calibrated() && _n >= WEIGHT_SAMPLE_COUNT) {
    _bootZeroDone = true;
    float g = grams();
    if (fabsf(g) < BOOT_ZERO_MAX_G) {
      LOG("LOADCELL", "Power-on zero: %.1f g of drift -> 0", g);
      tare();
    } else {
      LOG("LOADCELL", "Power-on zero skipped: %.1f g on the scale (items inside?) - saved zero kept", g);
    }
  }
  uint32_t now = millis();
  if (!_hx.is_ready()) {
    if (_available && now - _lastSampleMs > HX711_READY_TIMEOUT_MS) {
      _available = false;
      _stable = false;
      _state = WeightState::NO_STABLE_READING;
      LOG("ERROR", "HX711 stopped answering");
    }
    return;
  }
  float v = _hx.read();                       // ready: returns at once
  // A stuck HX711 (seen after the mount was handled) returns all-ones (-1),
  // all-zeros or the minimum code. Three in a row: power-cycle it - no one
  // has to type hxreset - and keep those values out of the average.
  int32_t code = (int32_t)v;
  if (code == -1 || code == 0 || code == -8388608) {
    // 2026-11-29: at most one power-cycle per HX711_RESET_GAP_MS, and the log line only for the first few and then
    // every 30th. Before, a dead HX711 was reset ~50x a second with a log line each time (7433 in 2 min on the
    // bench); that starved loop(), so the servo's closing sweep moved in visible jerks.
    if (++_junk >= 3) {
      _junk = 0;
      if (now - _lastResetMs >= HX711_RESET_GAP_MS) {
        _lastResetMs = now;
        _recoveries++;
        _quietReset = !(_recoveries <= 5 || _recoveries % 30 == 0);
        if (!_quietReset)
          LOG("ERROR", "HX711 returned nonsense 3x - power-cycling it (recovery #%lu)", (unsigned long)_recoveries);
        hxReset();
        _quietReset = false;
      }
    }
    _lastSampleMs = now;
    return;
  }
  _junk = 0;
  if (!_available) LOG("LOADCELL", "HX711 answering again");
  _available = true;
  _lastSampleMs = now;
  _window[_i] = v;
  _i = (_i + 1) % WEIGHT_SAMPLE_COUNT;
  if (_n < WEIGHT_SAMPLE_COUNT) _n++;
  float sum = 0;
  for (uint8_t k = 0; k < _n; k++) sum += _window[k];
  _raw = sum / _n;

  if (!calibrated() || _n < WEIGHT_SAMPLE_COUNT) { _stable = false; _state = WeightState::NO_STABLE_READING; return; }
  static bool warned = false;
  if (overloaded() != warned) {
    warned = !warned;
    if (warned) LOG("LOADCELL", "OVERLOAD: %.0f g is above the %.0f g load cell - remove weight", grams(), LOAD_CELL_CAPACITY_G);
    else LOG("LOADCELL", "back within the %.0f g range", LOAD_CELL_CAPACITY_G);
  }
  bool calm = spreadGrams() <= WEIGHT_STABILITY_THRESHOLD_G;
  if (!calm) { _calmSinceMs = 0; _stable = false; _state = WeightState::NO_STABLE_READING; return; }
  if (_calmSinceMs == 0) _calmSinceMs = now;
  if (now - _calmSinceMs < WEIGHT_STABLE_TIME_MS) return;
  if (!_stable) {
    _stable = true;
    float g = grams();
    if (!isnan(_lastStableG) && fabsf(g - _lastStableG) >= WEIGHT_CHANGE_THRESHOLD_G) {
      _changeKind = g > _lastStableG ? WeightState::WEIGHT_INCREASE : WeightState::WEIGHT_DECREASE;
      _changeDelta = g - _lastStableG;
      _changePending = true;
      _state = _changeKind;
      LOG("LOADCELL", "%s %+.1f g (now %.1f g)", weightStateName(_changeKind), _changeDelta, g);
    } else {
      _state = WeightState::STABLE_READING;
    }
    if (isnan(_lastStableG) || fabsf(g - _lastStableG) >= WEIGHT_CHANGE_THRESHOLD_G) _lastStableG = g;
  }
  // 0.7 (2026-11-29 bench: the idle scale crept ~1 g/min): pull a slow creep back to the last settled level.
  if (_track && _stable && !isnan(_lastStableG) && now - _lastTrackMs >= DRIFT_TRACK_EVERY_MS) {
    _lastTrackMs = now;
    float d = grams() - _lastStableG;
    if (fabsf(d) >= 0.05f && fabsf(d) <= DRIFT_TRACK_BAND_G) {
      _offset += (int32_t)lroundf(d * _factor);     // grams() is back at _lastStableG
      _trackedG += d;
      _trackDirty = true;
    }
  }
  if (_trackDirty && now - _lastTrackLogMs >= DRIFT_TRACK_SAVE_MS) {
    _lastTrackLogMs = now;
    _trackDirty = false;
    save();                                           // at most every DRIFT_TRACK_SAVE_MS (flash wear)
    LOG("LOADCELL", "Drift tracking: %+.1f g removed since boot (zero saved)", _trackedG);
  }
}

float LoadCellManager::grams() const {
  if (!calibrated() || isnan(_raw)) return NAN;
  return (_raw - (float)_offset) / _factor;
}

float LoadCellManager::spreadGrams() const {
  if (!calibrated() || _n == 0) return NAN;
  float lo = _window[0], hi = _window[0];
  for (uint8_t k = 1; k < _n; k++) { lo = min(lo, _window[k]); hi = max(hi, _window[k]); }
  return fabsf((hi - lo) / _factor);
}

bool LoadCellManager::takeChange(WeightState *kind, float *deltaG) {
  if (!_changePending) return false;
  _changePending = false;
  if (kind) *kind = _changeKind;
  if (deltaG) *deltaG = _changeDelta;
  return true;
}

bool LoadCellManager::averageNow(uint8_t n, float *out) {
  double sum = 0;
  for (uint8_t k = 0; k < n; k++) {
    if (!_hx.wait_ready_timeout(HX711_READY_TIMEOUT_MS, 2)) return false;
    sum += _hx.read();
    _lastSampleMs = millis();          // busy reading, not silent: no "stopped answering" alarm
  }
  *out = (float)(sum / n);
  return true;
}

bool LoadCellManager::tare() {
  float avg;
  if (!averageNow(20, &avg)) { LOG("ERROR", "Tare failed: HX711 not answering"); return false; }
  _offset = (int32_t)lroundf(avg);
  _n = 0; _stable = false; _lastStableG = NAN; _calmSinceMs = 0;
  save();
  LOG("LOADCELL", "Tare done: zero offset %ld counts (saved)", (long)_offset);
  return true;
}

bool LoadCellManager::calibrate(float knownGrams) {
  if (knownGrams <= 0) { LOG("ERROR", "cal needs the reference mass in grams, e.g. cal 500"); return false; }
  float avg;
  if (!averageNow(20, &avg)) { LOG("ERROR", "Calibration failed: HX711 not answering"); return false; }
  float counts = avg - (float)_offset;
  if (fabsf(counts) < 50) {
    LOG("ERROR", "Only %.0f counts above zero: is the mass on the platform, and was 'tare' run empty?", counts);
    return false;
  }
  _factor = counts / knownGrams;
  _n = 0; _stable = false; _lastStableG = NAN; _calmSinceMs = 0;
  save();
  LOG("LOADCELL", "Calibrated with %.1f g: %.0f counts -> factor %.4f counts/g (saved)",
      knownGrams, counts, _factor);
  return true;
}

void LoadCellManager::clearCalibration() {
  _offset = 0; _factor = 0; save();
  LOG("LOADCELL", "Calibration cleared");
}

void LoadCellManager::printStatus() {
  LOG("LOADCELL", "HX711 %s | raw %s | offset %ld | factor %s | weight %s (%.3f kg) | spread %s | %s",
      _available ? "OK" : "NOT RESPONDING",
      isnan(_raw) ? "n/a" : String(_raw, 0).c_str(), (long)_offset,
      calibrated() ? String(_factor, 4).c_str() : "not calibrated",
      fmtGrams(grams()).c_str(), isnan(kilograms()) ? 0.0f : kilograms(),
      fmtGrams(spreadGrams()).c_str(), weightStateName(_state));
}

void LoadCellManager::save() {
  Preferences p;
  if (!p.begin("reusebin", false)) return;
  p.putInt("lc_off", _offset);
  p.putFloat("lc_fac", _factor);
  p.putUChar("lc_gain", _gain);
  p.end();
}

void LoadCellManager::load() {
  Preferences p;
  if (!p.begin("reusebin", true)) return;
  _offset = p.getInt("lc_off", 0);
  _factor = p.getFloat("lc_fac", 0.0f);
  _gain = p.getUChar("lc_gain", LOAD_CELL_GAIN_DEFAULT);
  if (_gain != 64 && _gain != 128) _gain = LOAD_CELL_GAIN_DEFAULT;
  p.end();
}

bool LoadCellManager::setGain(uint8_t g) {
  if (g != 64 && g != 128) { LOG("ERROR", "gain must be 64 or 128"); return false; }
  _gain = g;
  // "forced" applies it with a read that waits for the HX711: only if it answers.
  _hx.set_gain(g == 64 ? HX711_CHANNEL_A_GAIN_64 : HX711_CHANNEL_A_GAIN_128, _available && _hx.is_ready());
  _n = 0; _stable = false; _calmSinceMs = 0; _lastStableG = NAN;
  bool hadCal = calibrated();
  _factor = 0.0f;                      // counts per gram change with the gain
  save();
  LOG("LOADCELL", "Gain %u set (saved)%s", g, hadCal ? " - calibration cleared: run tare + cal again" : "");
  return true;
}

void LoadCellManager::hxReset() {
  _hx.power_down();                    // PD_SCK HIGH > 60 us
  delay(2);
  _hx.power_up();
  _hx.set_gain(_gain == 64 ? HX711_CHANNEL_A_GAIN_64 : HX711_CHANNEL_A_GAIN_128, false);
  _n = 0; _stable = false; _calmSinceMs = 0;
  _lastSampleMs = millis();
  if (!_quietReset) LOG("LOADCELL", "HX711 power-cycled (PD_SCK high 2 ms, then low)");
}

void LoadCellManager::rawLog(uint8_t n) {
  LOG("LOADCELL", "rawlog: %u single readings (no averaging)", n);
  uint32_t t0 = millis();
  for (uint8_t i = 0; i < n; i++) {
    uint32_t w0 = millis();
    if (!_hx.wait_ready_timeout(HX711_READY_TIMEOUT_MS, 1)) {
      LOG("LOADCELL", "  #%02u +%5lu ms  NOT READY within %lu ms", i, (unsigned long)(millis() - t0),
          (unsigned long)HX711_READY_TIMEOUT_MS);
      continue;
    }
    uint32_t waited = millis() - w0;
    float v = _hx.read();
    _lastSampleMs = millis();
    LOG("LOADCELL", "  #%02u +%5lu ms  waited %3lu ms  raw %10.0f  (0x%06lX)", i, (unsigned long)(millis() - t0),
        (unsigned long)waited, v, (unsigned long)((int32_t)v & 0xFFFFFF));
  }
}
