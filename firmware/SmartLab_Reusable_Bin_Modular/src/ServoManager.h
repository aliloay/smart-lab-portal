// MG90S pressing the bin's existing foot-pedal linkage.
//
// Safety rules (enforced here, whatever the caller does):
//   * no movement at boot - the servo is not even attached until a command;
//   * no torque when idle - after returning to SERVO_IDLE_ANGLE it detaches;
//   * the pedal is held at most SERVO_MAX_HOLD_MS, then released by itself;
//   * angles are clamped to SERVO_SAFE_MIN/MAX_ANGLE;
//   * a LOCKOUT (set after a lid fault) refuses every movement except the
//     release, until cleared - a failure can never cause repeated motion;
//   * the angles are not known: open() is refused until both are saved
//     ("servo set idle <n>" / "servo set open <n>"), except manual
//     test-mode moves ("servo angle <n>").
// Servo power comes from the external 5 V rail with a common GND - never
// from an ESP32 pin.
#pragma once
#include <Arduino.h>
#include "config.h"

enum class ServoState : uint8_t { SAFE_IDLE, MOVING_TO_OPEN, HOLDING_OPEN, RELEASING, MANUAL };
const char *servoStateName(ServoState s);

class ServoManager {
 public:
  void begin();                        // loads the saved angles; does NOT move
  void update();                       // 0.13: called by the motor's own task every 20 ms; from the loop it does nothing

  bool calibrated() const { return _idle >= 0 && _open >= 0; }
  int idleAngle() const { return _idle; }
  int openAngle() const { return _open; }
  void setIdleAngle(int a);
  void setOpenAngle(int a);
  void setCloseMs(int ms);             // 0.10.4: how long the closing takes (saved)
  bool holding() const { return _state == ServoState::HOLDING_OPEN && _sweepAtF == (float)_sweepTo; }   // SERVO_MOVE_MS after the end of the opening move
  bool arrived() const { return _state != ServoState::RELEASING && _sweepAtF == (float)_sweepTo; }   // the opening move is finished
  bool pushFurther();                  // 0.10.4: lid still shut after the move: 2 deg more, at most SERVO_PUSH_MAX_DEG in all
  void lidLoose();                     // 0.10.7: the lid just left its seat: stop pushing, then lift the rest gently (once per opening)
  void relaxHold();                    // 0.10.5: lid is open: back off a little, so the motor does not strain against the end stop
  void setRelax(int deg);              // 0.10.5: by how many degrees (saved); 0 = off
  void setOpenMs(int ms);              // 0.10.3: how long the opening takes (saved); 0 = one direct move

  bool open();                         // press the pedal (holds until release() / max hold)
  void release();                      // back to idle angle, then detach (always allowed)
  bool manualAngle(int a);             // test mode: move to any safe angle, stays attached
  void stop();                         // detach now (no torque) wherever it is

  ServoState state() const { return _state; }
  bool atOpen() const { return _state == ServoState::HOLDING_OPEN; }
  bool idle() const { return _state == ServoState::SAFE_IDLE; }
  void lockout(const char *why);
  void clearLockout();
  bool lockedOut() const { return _locked; }
  void printStatus();

 private:
  bool moveTo(float angle);
  void step();
  static void motorTask(void *self);
  void moveReport(const char *what);   // how evenly the last move ran
  uint32_t _steps = 0, _maxGapMs = 0, _maxWriteUs = 0;
  int _idle = -1, _open = -1, _sweepTo = -1, _pushed = 0, _relax = 0;
  float _target = -1, _sweepAtF = -1, _sweepFrom = -1;
  uint32_t _lastStepMs = 0, _openMs = 0, _closeMs = 0;
  uint32_t _sweepStart = 0, _sweepDur = 0;
  float _looseDeg = SERVO_LOOSE_DEG, _mid = 0, _midV = 0, _midT = 0;      // see plan()
  void plan(float mid, float midV, float share);
  float planned(float t) const;            // the angle t seconds after the start of the move
  bool sweepStep();                       // eased move, one angle per servo frame; true while moving
  ServoState _state = ServoState::SAFE_IDLE;
  uint32_t _since = 0;
  bool _locked = false, _loose = false;
};
