#include "ServoManager.h"
#include <driver/mcpwm_prelude.h>
#include <Preferences.h>
#include "config.h"
#include "Log.h"

// 0.13.1 (30 Dec 2026, owner: "the motor is not smooth"): the pulse comes from the chip's motor-control unit (MCPWM).
// The LEDC driver behind ESP32Servo waits in a loop, with the processor blocked, until the last pulse width has taken effect
// (ledc_ll_set_duty_start). At one step per pulse every second step was lost (46 instead of 90) and the scale was held up.
// MCPWM takes a new width over by itself at the start of the next pulse.
class ServoPulse {
 public:
  bool attached() const { return _on; }
  bool attach(int pin, float us) {
    if (!_gen && !create(pin)) return false;
    if (!write(us)) return false;
    if (mcpwm_generator_set_force_level(_gen, -1, true) != ESP_OK) return false;
    _on = mcpwm_timer_start_stop(_timer, MCPWM_TIMER_START_NO_STOP) == ESP_OK;
    return _on;
  }
  bool write(float us) { return mcpwm_comparator_set_compare_value(_cmp, (uint32_t)lroundf(us * TICKS_PER_US)) == ESP_OK; }
  void detach() {                                       // the running pulse ends normally, then the line stays low: no torque
    if (!_on) return;
    mcpwm_timer_start_stop(_timer, MCPWM_TIMER_STOP_EMPTY);
    vTaskDelay(pdMS_TO_TICKS(25));
    mcpwm_generator_set_force_level(_gen, 0, true);
    _on = false;
  }

 private:
  static constexpr float TICKS_PER_US = 2.5f;           // 0.4 us = 0.04 deg
  bool create(int pin) {
    mcpwm_timer_config_t t = {};
    t.group_id = 0; t.clk_src = MCPWM_TIMER_CLK_SRC_DEFAULT; t.resolution_hz = 2500000;
    t.count_mode = MCPWM_TIMER_COUNT_MODE_UP; t.period_ticks = 50000;                       // 20 ms
    mcpwm_operator_config_t o = {}; o.group_id = 0;
    mcpwm_comparator_config_t c = {}; c.flags.update_cmp_on_tez = 1;
    mcpwm_generator_config_t g = {}; g.gen_gpio_num = pin;
    mcpwm_gen_handle_t gen = nullptr;
    if (mcpwm_new_timer(&t, &_timer) != ESP_OK || mcpwm_new_operator(&o, &_oper) != ESP_OK ||
        mcpwm_operator_connect_timer(_oper, _timer) != ESP_OK || mcpwm_new_comparator(_oper, &c, &_cmp) != ESP_OK ||
        mcpwm_new_generator(_oper, &g, &gen) != ESP_OK) return false;
    if (mcpwm_generator_set_force_level(gen, 0, true) != ESP_OK ||
        mcpwm_generator_set_action_on_timer_event(gen, MCPWM_GEN_TIMER_EVENT_ACTION(MCPWM_TIMER_DIRECTION_UP, MCPWM_TIMER_EVENT_EMPTY, MCPWM_GEN_ACTION_HIGH)) != ESP_OK ||
        mcpwm_generator_set_action_on_compare_event(gen, MCPWM_GEN_COMPARE_EVENT_ACTION(MCPWM_TIMER_DIRECTION_UP, _cmp, MCPWM_GEN_ACTION_LOW)) != ESP_OK ||
        mcpwm_timer_enable(_timer) != ESP_OK) return false;
    _gen = gen;
    return true;
  }
  mcpwm_timer_handle_t _timer = nullptr;
  mcpwm_oper_handle_t _oper = nullptr;
  mcpwm_cmpr_handle_t _cmp = nullptr;
  mcpwm_gen_handle_t _gen = nullptr;
  bool _on = false;
};
static ServoPulse g_servo;
// 0.13: the steps come from a task of their own, so the scale, the tag reader, the display and the network cannot delay them.
static SemaphoreHandle_t g_motor = xSemaphoreCreateRecursiveMutex();
struct MotorLock {
  MotorLock() { xSemaphoreTakeRecursive(g_motor, portMAX_DELAY); }
  ~MotorLock() { xSemaphoreGiveRecursive(g_motor); }
};

const char *servoStateName(ServoState s) {
  switch (s) {
    case ServoState::MOVING_TO_OPEN: return "MOVING_TO_OPEN";
    case ServoState::HOLDING_OPEN:   return "HOLDING_OPEN";
    case ServoState::RELEASING:      return "RELEASING";
    case ServoState::MANUAL:         return "MANUAL";
    default:                         return "SAFE_IDLE";
  }
}

void ServoManager::begin() {
  _openMs = SERVO_OPEN_MS; _closeMs = SERVO_CLOSE_MS; _relax = SERVO_RELAX_DEG;
  Preferences p;
  if (p.begin("reusebin", true)) {
    _idle = p.getInt("sv_idle", -1);
    _open = p.getInt("sv_open", -1);
    _openMs = constrain(p.getInt("sv_openms", SERVO_OPEN_MS), 0, SERVO_OPEN_MAX_MS);
    _closeMs = constrain(p.getInt("sv_closems", SERVO_CLOSE_MS), 0, SERVO_OPEN_MAX_MS);
    _relax = constrain(p.getInt("sv_relax", SERVO_RELAX_DEG), 0, SERVO_RELAX_MAX_DEG);
    p.end();
  }
  LOG("SERVO", "Ready on GPIO%u, NOT attached (no movement at boot)", PIN_SERVO);
  xTaskCreatePinnedToCore(motorTask, "motor", 4096, this, 5, nullptr, 1);
  if (calibrated()) LOG("SERVO", "Saved angles: idle %d, open %d, opening takes %lu ms, closing %lu ms", _idle, _open, (unsigned long)_openMs, (unsigned long)_closeMs);
  else LOG("SERVO", "Angles NOT set yet - lid opening refused until: servo set idle <n> / servo set open <n>");
}

bool ServoManager::moveTo(float angle) {
  angle = constrain(angle, (float)SERVO_SAFE_MIN_ANGLE, (float)SERVO_SAFE_MAX_ANGLE);
  float us = SERVO_PULSE_MIN_US + (SERVO_PULSE_MAX_US - SERVO_PULSE_MIN_US) * angle / 180.0f;
  uint32_t t0 = micros();
  if (!(g_servo.attached() ? g_servo.write(us) : g_servo.attach(PIN_SERVO, us))) {
    LOG("ERROR", "Servo pulse failed on GPIO%u", PIN_SERVO);
    return false;
  }
  _maxWriteUs = max(_maxWriteUs, (uint32_t)(micros() - t0));
  _target = angle;
  _since = millis();
  return true;
}

bool ServoManager::open() {
  MotorLock lock;
  if (_locked) { LOG("SERVO", "Refused: LOCKED OUT after a fault (servo clear to unlock)"); return false; }
  if (!calibrated()) { LOG("SERVO", "Refused: angles not set"); return false; }
  if (_state != ServoState::SAFE_IDLE) { LOG("SERVO", "Refused: busy (%s)", servoStateName(_state)); return false; }
  // Open with a sweep (1 degree every SERVO_OPEN_STEP_MS, update() does the steps), like closing: one full-speed
  // jump made the servo stutter under the pedal load (owner, lab 2026-11-17).
  float from = _target >= 0 ? _target : (_idle >= 0 ? _idle : _open);
  _pushed = 0;
  _loose = false;
  if (!moveTo(from)) return false;
  _sweepFrom = _sweepAtF = from;
  _sweepTo = _open;
  _sweepStart = _lastStepMs = millis();
  _sweepDur = _openMs;
  // 0.13.3: one even movement, fast enough to keep the string tight. The free lid needs 0.25 s to come up; the 1.8 s move took
  // 0.6 s for that part, so the string went slack and pulled again. Slower at that angle (0.13.2) was worse (owner, 30 Dec).
  plan(from, 0, 0);
  if (_openMs == 0) {                       // direct: full torque all the way, the pedal cannot stick
    if (!moveTo(_open)) return false;
    _sweepAtF = _sweepTo;
  }
  _state = ServoState::MOVING_TO_OPEN;
  LOG("SERVO", "Pressing the pedal -> %d deg (eased, %lu ms)", _open, (unsigned long)_openMs);
  return true;
}

void ServoManager::release() {
  MotorLock lock;
  if (_state == ServoState::SAFE_IDLE) return;
  int to = _idle >= 0 ? _idle : (int)lroundf(_target);       // no idle angle saved: stay put, then detach
  // Close gently: step 1 degree every SERVO_CLOSE_STEP_MS (update() does the steps).
  _sweepTo = to;
  _sweepFrom = _sweepAtF = _target >= 0 ? _target : (float)to;
  _sweepStart = _lastStepMs = millis();
  _sweepDur = _closeMs;
  // Slow down before the lid meets the rim: a soft landing.
  float dir = to > _sweepFrom ? 1.0f : -1.0f, soft = to - dir * SERVO_LAND_DEG;
  if ((soft - _sweepFrom) * dir > 5.0f) plan(soft, dir * SERVO_LAND_DEG_S, 0.6f); else plan(_sweepFrom, 0, 0);
  if (_closeMs == 0) { moveTo(to); _sweepAtF = to; }
  _state = ServoState::RELEASING;
  _since = millis();
  LOG("SERVO", "Releasing -> %d deg (eased, %lu ms)", to, (unsigned long)_closeMs);
}

bool ServoManager::manualAngle(int a) {
  MotorLock lock;
  if (_locked) { LOG("SERVO", "Refused: LOCKED OUT (servo clear)"); return false; }
  if (a < SERVO_SAFE_MIN_ANGLE || a > SERVO_SAFE_MAX_ANGLE) {
    LOG("SERVO", "Refused: %d is outside %d..%d", a, SERVO_SAFE_MIN_ANGLE, SERVO_SAFE_MAX_ANGLE);
    return false;
  }
  if (!moveTo(a)) return false;
  _state = ServoState::MANUAL;
  LOG("SERVO", "Manual -> %d deg (holding; 'servo stop' removes torque)", a);
  return true;
}

void ServoManager::stop() {
  MotorLock lock;
  if (g_servo.attached()) g_servo.detach();
  _state = ServoState::SAFE_IDLE;
  LOG("SERVO", "Stopped and detached (no torque)");
}

void ServoManager::update() {}

void ServoManager::motorTask(void *self) {
  TickType_t next = xTaskGetTickCount();
  for (;;) {
    vTaskDelayUntil(&next, pdMS_TO_TICKS(SERVO_FRAME_MS));
    MotorLock lock;
    ((ServoManager *)self)->step();
  }
}

void ServoManager::moveReport(const char *what) {
  LOG("SERVO", "%s: %lu steps, longest pause between two steps %lu ms, slowest step call %lu us", what, (unsigned long)_steps, (unsigned long)_maxGapMs, (unsigned long)_maxWriteUs);
  _steps = _maxGapMs = _maxWriteUs = 0;
}

void ServoManager::step() {
  uint32_t el = millis() - _since;
  switch (_state) {
    case ServoState::MOVING_TO_OPEN:
      if (sweepStep()) break;                         // still moving towards the open angle
      if (el >= SERVO_MOVE_MS) { _state = ServoState::HOLDING_OPEN; _since = millis(); moveReport("Opening"); }
      break;
    case ServoState::HOLDING_OPEN:
      if (sweepStep()) break;                         // backing off a little (relaxHold)
      if (el >= SERVO_MAX_HOLD_MS) { LOG("SERVO", "Max hold %lu ms reached - releasing", (unsigned long)SERVO_MAX_HOLD_MS); release(); }
      break;
    case ServoState::RELEASING:
      if (sweepStep()) break;                         // still moving towards the idle angle
      if (el >= SERVO_MOVE_MS) {
        if (g_servo.attached()) g_servo.detach();     // no holding torque at rest
        _state = ServoState::SAFE_IDLE;
        LOG("SERVO", "At rest, detached");
        moveReport("Closing");
      }
      break;
    case ServoState::MANUAL:
      if (el >= SERVO_MAX_HOLD_MS) { LOG("SERVO", "Manual hold timeout - detaching"); stop(); }
      break;
    default: break;
  }
}

// 2026-11-17 lab (owner: "moves in microsteps, not smooth"): 1 degree every 4-8 ms was faster than the servo's own
// 50 Hz pulse, so it jumped ~5 degrees per pulse and stopped. Now one angle per SERVO_FRAME_MS on an ease-in-out
// curve over a fixed time: smooth start, fast middle, soft stop.
bool ServoManager::sweepStep() {
  if (_sweepAtF == (float)_sweepTo || _sweepDur == 0) return false;
  uint32_t now = millis();
  if (now - _lastStepMs < SERVO_FRAME_MS / 2) return true;      // the move was started just before this step
  _maxGapMs = max(_maxGapMs, now - _lastStepMs);
  _steps++;
  _lastStepMs = now;
  uint32_t el = now - _sweepStart;
  if (el >= _sweepDur) { _sweepAtF = _sweepTo; moveTo(_sweepAtF); return false; }
  _sweepAtF = planned(el / 1000.0f);
  if (_sweepAtF == (float)_sweepTo) _sweepAtF += _sweepFrom < _sweepTo ? -0.01f : 0.01f;   // only the end of the time ends the move
  moveTo(_sweepAtF);                                 // also restarts _since
  return true;
}

void ServoManager::setIdleAngle(int a) {
  _idle = constrain(a, SERVO_SAFE_MIN_ANGLE, SERVO_SAFE_MAX_ANGLE);
  Preferences p; if (p.begin("reusebin", false)) { p.putInt("sv_idle", _idle); p.end(); }
  LOG("SERVO", "Idle angle saved: %d", _idle);
}

void ServoManager::setOpenAngle(int a) {
  _open = constrain(a, SERVO_SAFE_MIN_ANGLE, SERVO_SAFE_MAX_ANGLE);
  Preferences p; if (p.begin("reusebin", false)) { p.putInt("sv_open", _open); p.end(); }
  LOG("SERVO", "Open (pedal pressed) angle saved: %d", _open);
}

bool ServoManager::pushFurther() {
  MotorLock lock;
  if (_state != ServoState::MOVING_TO_OPEN && _state != ServoState::HOLDING_OPEN) return false;
  if (_pushed >= SERVO_PUSH_MAX_DEG || millis() - _sweepStart < _sweepDur + SERVO_PUSH_WAIT_MS) return false;
  _pushed += 2;
  _sweepFrom = _sweepAtF = _target;
  _sweepTo = constrain(_sweepTo + (_open < _idle ? -2 : 2), SERVO_SAFE_MIN_ANGLE, SERVO_SAFE_MAX_ANGLE);
  _sweepStart = _lastStepMs = millis();
  _sweepDur = SERVO_PUSH_MS;
  plan(_sweepFrom, 0, 0);
  _state = ServoState::MOVING_TO_OPEN;
  LOG("SERVO", "Lid still shut: 2 deg more -> %d deg", _sweepTo);
  return true;
}

// 0.13.2 (video of 30 Dec, 20:21): with one curve over the whole way the lid came free after 0.9 s, when the motor was at its
// fastest. It jumped ahead of the string in 0.17 s, stood still for 0.1 s until the string was tight again, then went on.
// A way can have two parts that join at speed: _mid is passed at _midV (deg/s) after _midT seconds (used for closing).
void ServoManager::plan(float mid, float midV, float share) {
  _mid = mid;
  _midV = midV;
  _midT = share * _sweepDur / 1000.0f;
}

// Smoothest curve from x0 (speed v0) to x1 (speed v1) in T seconds, no acceleration at both ends.
static float quintic(float x0, float v0, float x1, float v1, float T, float t) {
  if (T <= 0) return x1;
  float h = x1 - x0, s = t / T, a = v0 * T, b = v1 * T;
  return x0 + a * s + s * s * s * ((10 * h - 6 * a - 4 * b) + s * ((-15 * h + 8 * a + 7 * b) + s * (6 * h - 3 * a - 3 * b)));
}

float ServoManager::planned(float t) const {
  float end = _sweepDur / 1000.0f;
  if (t < 0) t = 0;
  return t < _midT ? quintic(_sweepFrom, 0, _mid, _midV, _midT, t) : quintic(_mid, _midV, _sweepTo, 0, end - _midT, t - _midT);
}

// The reed has just seen the lid leave its seat: keep the angle for the log (the string gets longer with use).
void ServoManager::lidLoose() {
  MotorLock lock;
  if (_loose || _pushed || _state != ServoState::MOVING_TO_OPEN || _openMs == 0 || _sweepAtF == (float)_sweepTo) return;
  _loose = true;
  float at = planned(((float)(millis() - _sweepStart) - REED_DEBOUNCE_MS - 10.0f) / 1000.0f);
  float lo = min(_idle, _open) + 5.0f, hi = max(_idle, _open) - 5.0f;
  if (lo < hi) _looseDeg = constrain(0.6f * _looseDeg + 0.4f * at, lo, hi);
}

void ServoManager::relaxHold() {
  MotorLock lock;
  if (_relax <= 0 || (_state != ServoState::MOVING_TO_OPEN && _state != ServoState::HOLDING_OPEN)) return;
  int back = min(_relax, abs(_idle - _open) / 2);      // never more than half of the opening
  _sweepFrom = _sweepAtF = _target;
  _sweepTo = (int)lroundf(_target) + (_open < _idle ? back : -back);
  _sweepStart = _lastStepMs = millis();
  _sweepDur = SERVO_RELAX_MS;
  plan(_sweepFrom, 0, 0);
  if (_state == ServoState::MOVING_TO_OPEN) moveReport("Opening");
  _state = ServoState::HOLDING_OPEN;
  LOG("SERVO", "Lid came free at %.1f deg", _looseDeg);
  LOG("SERVO", "Lid open: %d deg back -> %d deg (less strain while holding)", back, _sweepTo);
}

void ServoManager::setRelax(int deg) {
  _relax = constrain(deg, 0, SERVO_RELAX_MAX_DEG);
  Preferences p; if (p.begin("reusebin", false)) { p.putInt("sv_relax", _relax); p.end(); }
  LOG("SERVO", "Back-off while holding saved: %d deg", _relax);
}

void ServoManager::setCloseMs(int ms) {
  _closeMs = constrain(ms, 0, SERVO_OPEN_MAX_MS);
  Preferences p; if (p.begin("reusebin", false)) { p.putInt("sv_closems", (int)_closeMs); p.end(); }
  LOG("SERVO", "Closing time saved: %lu ms", (unsigned long)_closeMs);
}

void ServoManager::setOpenMs(int ms) {
  _openMs = constrain(ms, 0, SERVO_OPEN_MAX_MS);
  Preferences p; if (p.begin("reusebin", false)) { p.putInt("sv_openms", (int)_openMs); p.end(); }
  LOG("SERVO", "Opening time saved: %lu ms", (unsigned long)_openMs);
}

void ServoManager::lockout(const char *why) {
  _locked = true;
  LOG("ERROR", "Servo LOCKED OUT: %s", why);
}

void ServoManager::clearLockout() {
  _locked = false;
  LOG("SERVO", "Lockout cleared");
}

void ServoManager::printStatus() {
  LOG("SERVO", "%s | %s | idle %d, open %d%s | target %.1f | opening %lu ms, closing %lu ms, back-off %d deg", servoStateName(_state),
      g_servo.attached() ? "attached" : "detached", _idle, _open,
      calibrated() ? "" : " (NOT SET)", _target, (unsigned long)_openMs, (unsigned long)_closeMs, _relax);
  if (_locked) LOG("SERVO", "LOCKED OUT");
}
