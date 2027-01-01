#include "LoadCellManager.h"
#include <Preferences.h>
#include "config.h"
#include "Log.h"

static_assert(WEIGHT_SAMPLE_COUNT >= 2 && WEIGHT_SAMPLE_COUNT <= 32, "WEIGHT_SAMPLE_COUNT 2..32");

// The HX711 is used by the reader task; tare, calibration, reset and tests borrow it.
struct ChipLock {
  SemaphoreHandle_t s;
  explicit ChipLock(SemaphoreHandle_t h) : s(h) { if (s) xSemaphoreTake(s, portMAX_DELAY); }
  ~ChipLock() { if (s) xSemaphoreGive(s); }
};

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
  _chip = xSemaphoreCreateMutex();
  _queue = xQueueCreate(24, sizeof(Reading));
  if (_available) {
    _hx.reset();                          // safe now: a sample is ready
    _hx.set_gain(_gain == 64 ? HX711_CHANNEL_A_GAIN_64 : HX711_CHANNEL_A_GAIN_128, true);
  }
  if (!_available) {
    LOG("ERROR", "HX711 not responding (DT never went LOW in %lu ms): check VCC, GND, DT, SCK",
        (unsigned long)HX711_READY_TIMEOUT_MS);
    xTaskCreatePinnedToCore(readerTask, "scale", 3072, this, 3, nullptr, 1);   // it may be connected later
    return false;
  }
  _lastSampleMs = millis();
  xTaskCreatePinnedToCore(readerTask, "scale", 3072, this, 3, nullptr, 1);     // 0.13: reads whatever the loop is doing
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
  Reading r;
  while (_queue && xQueueReceive(_queue, &r, 0) == pdTRUE) take(r.v, r.at);
  if (_available && millis() - _lastSampleMs > HX711_READY_TIMEOUT_MS) lost("HX711 stopped answering");
  if (!_available && _bad && _resetAllowed && millis() - _lastResetMs >= HX711_RESET_GAP_MS) {
    _lastResetMs = millis();
    _recoveries++;
    _quietReset = !(_recoveries <= 5 || _recoveries % 30 == 0);
    if (!_quietReset) LOG("ERROR", "HX711 gives no usable readings - power-cycling it (recovery #%lu)", (unsigned long)_recoveries);
    hxReset();
    _quietReset = false;
  }
}

void LoadCellManager::readerTask(void *self) {
  LoadCellManager *m = (LoadCellManager *)self;
  for (;;) {
    vTaskDelay(pdMS_TO_TICKS(5));
    if (xSemaphoreTake(m->_chip, 0) != pdTRUE) continue;       // tare, calibration or a reset has it
    bool got = m->_hx.is_ready();
    Reading r{0, 0};
    if (got) { r.v = m->_hx.read(); r.at = millis(); }
    xSemaphoreGive(m->_chip);
    if (got && xQueueSend(m->_queue, &r, 0) != pdTRUE) {       // full: the loop was busy for long, drop the oldest
      Reading old;
      xQueueReceive(m->_queue, &old, 0);
      xQueueSend(m->_queue, &r, 0);
    }
  }
}

void LoadCellManager::pauseReader(bool on) {
  if (!_chip) return;
  if (on) xSemaphoreTake(_chip, portMAX_DELAY); else xSemaphoreGive(_chip);
}

void LoadCellManager::lost(const char *why) {
  if (_available) LOG("ERROR", "%s: check the scale's wires (DT, SCK, 3.3 V, GND)", why);
  _available = false;
  _stable = false;
  _n = _i = 0;
  _raw = NAN;                                  // no number at all is better than a wrong one
  _calmSinceMs = _tightSinceMs = 0;
  _good = 0;
  _state = WeightState::NO_STABLE_READING;
}

void LoadCellManager::settleAt(float g) {
  _nChanges = 0;
  if (!isnan(g)) _lastStableG = g;
}

void LoadCellManager::pushChange(float delta, float g) {
  if (_nChanges == sizeof _changes / sizeof _changes[0]) {     // full: add it to the last one, nothing is lost
    _changes[_nChanges - 1].delta += delta;
    _changes[_nChanges - 1].now = g;
    return;
  }
  _changes[_nChanges++] = {delta, g};
}

void LoadCellManager::take(float v, uint32_t now) {
  int32_t code = (int32_t)v;
  uint32_t gap = now - _lastSampleMs;
  bool same = v == _lastV;
  _lastV = v;
  _same = same ? (uint8_t)min(_same + 1, 250) : 0;
  _lastSampleMs = now;
  // -1, 0 and the lowest code are what a stuck chip sends; readings that come too fast mean the data line hangs LOW.
  bool bad = code == -1 || code == 0 || code == -8388608 || gap < HX711_MIN_GAP_MS || _same >= HX711_SAME_LIMIT;
  if (bad) {
    _good = 0;
    if (_bad < 250) _bad++;
    if (_bad >= HX711_BAD_LIMIT || _same >= HX711_SAME_LIMIT) lost("The scale sends no real readings");
    return;                                    // never into the average
  }
  _bad = 0;
  if (!_available) {
    if (++_good < HX711_GOOD_LIMIT) return;
    LOG("LOADCELL", "HX711 answering again");
    _available = true;
    _n = _i = 0;
  }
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
  float spread = spreadGrams();
  if (spread > WEIGHT_STABILITY_THRESHOLD_G) {
    _calmSinceMs = _tightSinceMs = 0; _stable = false; _state = WeightState::NO_STABLE_READING; return;
  }
  if (_calmSinceMs == 0) _calmSinceMs = now ? now : 1;
  if (spread > CHANGE_SPREAD_G) _tightSinceMs = 0; else if (_tightSinceMs == 0) _tightSinceMs = now ? now : 1;
  bool quick = _tightSinceMs && now - _tightSinceMs >= CHANGE_CALM_MS;
  if (!quick && now - _calmSinceMs < WEIGHT_STABLE_TIME_MS) return;
  _stable = true;
  float g = grams();
  // 0.13: compared all the time, not only when the scale has just come to rest
  if (isnan(_lastStableG)) _lastStableG = g;
  else if (fabsf(g - _lastStableG) >= WEIGHT_CHANGE_THRESHOLD_G) {
    float d = g - _lastStableG;
    _state = d > 0 ? WeightState::WEIGHT_INCREASE : WeightState::WEIGHT_DECREASE;
    LOG("LOADCELL", "%s %+.1f g (now %.1f g)", weightStateName(_state), d, g);
    pushChange(d, g);
    _lastStableG = g;
  } else if (_state == WeightState::NO_STABLE_READING) _state = WeightState::STABLE_READING;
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

bool LoadCellManager::takeChange(WeightState *kind, float *deltaG, float *nowG) {
  if (!_nChanges) return false;
  Change c = _changes[0];
  _nChanges--;
  for (uint8_t k = 0; k < _nChanges; k++) _changes[k] = _changes[k + 1];
  if (kind) *kind = c.delta > 0 ? WeightState::WEIGHT_INCREASE : WeightState::WEIGHT_DECREASE;
  if (deltaG) *deltaG = c.delta;
  if (nowG) *nowG = c.now;
  return true;
}


bool LoadCellManager::averageNow(uint8_t n, float *out) {
  // 0.13: a zero taken from a hanging data line moved the scale by 60 g (30 Dec). Now only real, calm readings count.
  double sum = 0;
  float lo = 0, hi = 0;
  uint32_t last = 0;
  uint8_t tooFast = 0;
  for (uint8_t k = 0; k < n; k++) {
    float v;
    {
      ChipLock lock(_chip);
      if (!_hx.wait_ready_timeout(HX711_READY_TIMEOUT_MS, 2)) return false;
      v = _hx.read();
    }
    uint32_t at = millis();
    if (last && at - last < HX711_MIN_GAP_MS) tooFast++;
    last = at;
    _lastSampleMs = at;                // busy reading, not silent: no "stopped answering" alarm
    if (k == 0) lo = hi = v;
    lo = min(lo, v); hi = max(hi, v);
    sum += v;
  }
  if (_queue) xQueueReset(_queue);
  float limit = calibrated() ? 5.0f * fabsf(_factor) : 20000.0f;
  if (tooFast > 3 || lo == hi || hi - lo > limit) {
    LOG("ERROR", "The readings are not usable (%s)", tooFast > 3 || lo == hi ? "data line hangs" : "scale not still");
    return false;
  }
  *out = (float)(sum / n);
  return true;
}

bool LoadCellManager::tare() {
  float avg;
  if (!averageNow(20, &avg)) { LOG("ERROR", "Tare failed: the old zero is kept"); return false; }
  _offset = (int32_t)lroundf(avg);
  _n = _i = 0; _stable = false; _lastStableG = NAN; _calmSinceMs = _tightSinceMs = 0; _nChanges = 0;
  save();
  LOG("LOADCELL", "Tare done: zero offset %ld counts (saved)", (long)_offset);
  return true;
}

bool LoadCellManager::calibrate(float knownGrams) {
  if (knownGrams <= 0) { LOG("ERROR", "cal needs the reference mass in grams, e.g. cal 500"); return false; }
  float avg;
  if (!averageNow(20, &avg)) { LOG("ERROR", "Calibration failed: the old one is kept"); return false; }
  float counts = avg - (float)_offset;
  if (fabsf(counts) < 50) {
    LOG("ERROR", "Only %.0f counts above zero: is the mass on the platform, and was 'tare' run empty?", counts);
    return false;
  }
  _factor = counts / knownGrams;
  _n = _i = 0; _stable = false; _lastStableG = NAN; _calmSinceMs = _tightSinceMs = 0; _nChanges = 0;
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
  ChipLock lock(_chip);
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
  ChipLock lock(_chip);
  _hx.power_down();                    // PD_SCK HIGH > 60 us
  delay(2);
  _hx.power_up();
  _hx.set_gain(_gain == 64 ? HX711_CHANNEL_A_GAIN_64 : HX711_CHANNEL_A_GAIN_128, false);
  _n = _i = 0; _stable = false; _calmSinceMs = _tightSinceMs = 0;
  _lastSampleMs = millis();
  if (!_quietReset) LOG("LOADCELL", "HX711 power-cycled (PD_SCK high 2 ms, then low)");
}

void LoadCellManager::rawLog(uint8_t n) {
  ChipLock lock(_chip);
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
