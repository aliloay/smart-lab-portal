// Load cell + HX711 under the reusable bin (this bin only - the consumable
// bin has its own). Non-blocking: update() takes a sample only when the
// HX711 has one ready.
//
//   raw        latest averaged ADC counts (always available while the HX711 answers)
//   grams      (raw - zero offset) / factor   - NAN until calibrated
//   state      NO_STABLE_READING / STABLE_READING, plus a one-shot
//              WEIGHT_INCREASE / WEIGHT_DECREASE when a new stable mass
//              differs from the previous one by >= WEIGHT_CHANGE_THRESHOLD_G
//
// Calibration (saved in flash, never assumed): tare, then cal <grams> with
// a reference mass weighed on a trusted scale.
#pragma once
#include <Arduino.h>
#include <HX711.h>
#include "config.h"

enum class WeightState : uint8_t { NO_STABLE_READING, STABLE_READING, WEIGHT_INCREASE, WEIGHT_DECREASE };
const char *weightStateName(WeightState s);

class LoadCellManager {
 public:
  bool begin();
  void update();                       // call every loop()

  bool available() const { return _available; }
  bool calibrated() const { return _factor != 0.0f; }
  float raw() const { return _raw; }                       // averaged counts, NAN if none yet
  float grams() const;                                     // NAN if not calibrated / no data
  float kilograms() const { float g = grams(); return isnan(g) ? NAN : g / 1000.0f; }
  bool stable() const { return _stable; }
  float stableGrams() const { return _stable ? grams() : NAN; }
  float lastSettled() const { return _lastStableG; }        // 0.13
  bool overloaded() const { float g = grams(); return !isnan(g) && g > LOAD_CELL_CAPACITY_G; }
  float spreadGrams() const;                               // window spread (calibrated only)
  WeightState state() const { return _state; }
  // The last change event (one-shot): returns true once per change.
  bool takeChange(WeightState *kind, float *deltaG, float *nowG = nullptr);

  // Calibration
  bool tare();                         // current load = zero (blocking ~1 s)
  bool calibrate(float knownGrams);    // a known mass is on it now (blocking ~1 s)
  int32_t offset() const { return _offset; }
  float factor() const { return _factor; }
  void clearCalibration();
  void printStatus();
  void hxReset();                      // power-cycle the HX711 through PD_SCK
  void allowReset(bool on) { _resetAllowed = on; }          // 0.13: never while the motor moves
  void settleAt(float g);              // 0.13: a request ended at this weight: later changes are counted from here
  void pauseReader(bool on);           // 0.13: direct access to the pins (hxprobe)
  bool setGain(uint8_t gain);          // 128 or 64 (channel A); clears the calibration
  uint8_t gain() const { return _gain; }
  void rawLog(uint8_t n);              // n single readings, each with its wait time (blocking)
  // Idle drift tracking (0.7): while on, a settled reading that creeps less than DRIFT_TRACK_BAND_G away from
  // the last settled level is pulled back to it by moving the zero. Real changes (an item) are far bigger.
  void setDriftTracking(bool on) { _track = on; }
  float driftCorrectedG() const { return _trackedG; }

 private:
  bool averageNow(uint8_t n, float *out);   // blocking helper for tare / cal only
  void take(float v, uint32_t at);     // one reading from the reader task
  void lost(const char *why);          // the scale cannot be trusted now
  void pushChange(float delta, float now);
  static void readerTask(void *self);
  void save();
  void load();

  HX711 _hx;
  bool _available = false;
  int32_t _offset = 0;
  float _factor = 0.0f;
  uint8_t _gain = LOAD_CELL_GAIN_DEFAULT;
  uint8_t _junk = 0;                   // nonsense readings in a row
  uint32_t _recoveries = 0;
  uint32_t _lastResetMs = 0;          // last automatic power-cycle (rate limit)
  bool _quietReset = false;            // suppress the per-reset log line
  bool _track = false;
  uint32_t _lastTrackMs = 0, _lastTrackSaveMs = 0, _lastTrackLogMs = 0;
  float _trackedG = 0;                 // total drift removed since boot (grams)
  bool _trackDirty = false;
  float _window[32];
  uint8_t _n = 0, _i = 0;
  bool _bootZeroDone = false;
  float _raw = NAN;
  uint32_t _lastSampleMs = 0;
  bool _stable = false;
  uint32_t _calmSinceMs = 0;
  float _lastStableG = NAN;
  WeightState _state = WeightState::NO_STABLE_READING;
  // 0.13: changes wait here in order, so 'taken' and 'put back' in quick succession are both reported
  struct Change { float delta, now; };
  Change _changes[6];
  uint8_t _nChanges = 0;
  float _changeNow = NAN;
  struct Reading { float v; uint32_t at; };
  QueueHandle_t _queue = nullptr;
  SemaphoreHandle_t _chip = nullptr;   // who may talk to the HX711
  bool _resetAllowed = true;
  uint8_t _bad = 0, _good = 0, _same = 0;
  float _lastV = NAN;
  uint32_t _tightSinceMs = 0;
};
