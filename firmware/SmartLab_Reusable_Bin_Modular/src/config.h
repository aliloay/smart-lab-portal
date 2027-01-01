// ===========================================================================
// SMART LAB - REUSABLE EQUIPMENT BIN - configuration (the ONLY file to edit)
// ===========================================================================
// Every value marked VERIFY is a placeholder that must be measured on the
// real bin. Nothing here is a measured result. Unknown hardware (the old
// RFID reader) stays disabled until its model is identified.
// ===========================================================================
#pragma once
#include <Arduino.h>

// ---------------------------------------------------------------- mode -----
// HARDWARE_TEST_MODE : bring-up. Only the components enabled below are
//                      started; each can be tested alone from the Serial
//                      Monitor (115200 baud, "Newline"). The servo NEVER
//                      moves unless you type a servo command.
// FULL_SYSTEM_MODE   : the complete bin (Wi-Fi, portal, transactions).
#define HARDWARE_TEST_MODE 1
#define FULL_SYSTEM_MODE   2
#ifndef BIN_MODE                       // (a build can also pass -DBIN_MODE=2)
#define BIN_MODE FULL_SYSTEM_MODE
#endif

// ------------------------------------------- which parts are connected -----
// HARDWARE_TEST_MODE: comment a line out = that part is not started at all,
// so a missing part can never block testing another one.
#define ENABLE_LOAD_CELL_TEST
#define ENABLE_LCD_TEST
#define ENABLE_NFC_TEST
#define ENABLE_SERVO_TEST
#define ENABLE_REED_TEST
// #define ENABLE_RFID_TEST        // needs RFID_READER_MODEL != RFID_NONE

// FULL_SYSTEM_MODE starts everything except the RFID reader, which stays
// optional (see RFID below).

// ---------------------------------------------------------------- pins -----
// Proposed pin map (change here only if the wiring is different).
constexpr uint8_t PIN_HX711_DT  = 32;
constexpr uint8_t PIN_HX711_SCK = 33;
constexpr uint8_t PIN_I2C_SDA   = 21;   // LCD backpack (I2C bus 0)
// PN532 on its own I2C bus (Wire1) - separate wiring, the LCD can't disturb it.
constexpr uint8_t PIN_NFC_SDA   = 18;   // as wired on the bin (the door has them the other way round)
constexpr uint8_t PIN_NFC_SCL   = 19;
constexpr uint8_t PIN_I2C_SCL   = 22;
constexpr uint8_t PIN_SERVO     = 25;   // signal only - servo power from the external 5 V rail
constexpr uint8_t PIN_REED      = 27;   // reed between this pin and GND, internal pull-up
// The 3.3 V I2C pins must never see 5 V: measure the LCD backpack's SDA/SCL
// pull-up voltage before connecting it (hardware decision, not firmware).

// ----------------------------------------------------------- load cell -----
// No calibration factor is assumed. Until "cal <grams>" is run, only raw
// counts are reported and every weight is "not calibrated".
// HX711 gain (channel A): 128 = +-0.5*AVDD/128 (~+-10 mV here), 64 = twice the
// range. Changed with "gain 64|128" (saved); this is only the first-boot value.
constexpr uint8_t  LOAD_CELL_GAIN_DEFAULT       = 128;
// The bin's load cell is a 1 kg bar (label on the cell, 2026-10-08). Above this
// the reading is flagged OVERLOAD (a heavier load can bend the bar for good).
constexpr float    LOAD_CELL_CAPACITY_G         = 1000.0f;
constexpr uint8_t  WEIGHT_SAMPLE_COUNT          = 10;     // moving window (samples)
constexpr uint32_t BOOT_ZERO_AFTER_MS           = 5000;   // power-on zero: let the scale settle first
constexpr float    BOOT_ZERO_MAX_G              = 10.0f;  // below this at power-on = drift, zeroed; above = items, kept
constexpr float    WEIGHT_STABILITY_THRESHOLD_G = 2.0f;   // VERIFY: max spread in the window to call it stable
constexpr uint32_t WEIGHT_STABLE_TIME_MS        = 1000;   // VERIFY: spread must hold this long
constexpr float    WEIGHT_CHANGE_THRESHOLD_G    = 4.0f;   // 0.10 (29 Nov): was 10 g - an ESP32 (8.8 g) lifted out by hand went unseen; noise is 0.2 g
constexpr uint32_t HX711_READY_TIMEOUT_MS       = 1500;   // no sample this long = HX711 unavailable
constexpr uint32_t HX711_RESET_GAP_MS           = 2000;   // at most one automatic HX711 power-cycle per 2 s
// 0.13: a loose data wire (30 Dec) gave the same number again and again, 160 times a second. The HX711 makes 10 a second.
constexpr uint32_t HX711_MIN_GAP_MS             = 50;     // two readings closer than this are not real
constexpr uint8_t  HX711_BAD_LIMIT              = 5;      // this many bad ones in a row = scale fault
constexpr uint8_t  HX711_SAME_LIMIT             = 20;     // the same number this often in a row = frozen (real ones always differ)
constexpr uint8_t  HX711_GOOD_LIMIT             = 10;     // good ones in a row before the scale is trusted again
constexpr float    CHANGE_SPREAD_G              = 1.2f;   // a change counts when the readings agree this well ...
constexpr uint32_t CHANGE_CALM_MS               = 300;    // ... for this long (or WEIGHT_STABLE_TIME_MS at the wider limit)
constexpr float    WEIGHT_SEND_STEP_G           = 1.0f;   // a smaller settled difference than this is not sent on its own
constexpr uint32_t WEIGHT_SEND_GAP_MS           = 3000;
constexpr uint32_t LID_BY_HAND_MS               = 150;    // lid open without a request for this long = alarm
constexpr float    DRIFT_TRACK_BAND_G           = 1.5f;   // idle creep smaller than this is removed
constexpr uint32_t DRIFT_TRACK_EVERY_MS         = 5000;   // one small correction per 5 s at most
constexpr uint32_t DRIFT_TRACK_SAVE_MS          = 600000; // corrected zero saved at most every 10 min
constexpr uint32_t ENROLL_TAG_TIMEOUT_MS        = 30000;  // guided tagging: wait this long for the tag
constexpr float    PORTAL_TARE_MAX_G            = 60.0f;  // portal tare refused above this (cannot zero a full bin)
constexpr uint32_t WEIGH_BEFORE_TIMEOUT_MS      = 3000;   // wait this long for a stable "before"
constexpr uint32_t WEIGH_AFTER_TIMEOUT_MS       = 6000;   // the bin swings after the lid closes

// ----------------------------------------------------------------- LCD -----
// 0 = find it with an I2C scan (0x20-0x27, 0x38-0x3F, never PN532_ADDR).
constexpr uint8_t  LCD_I2C_ADDRESS = 0;
constexpr uint8_t  LCD_COLS = 16, LCD_ROWS = 2;
constexpr uint32_t LCD_MESSAGE_MS  = 4000;   // a result stays on screen this long

// ----------------------------------------------------------------- NFC -----
constexpr uint8_t  PN532_ADDR   = 0x24;   // what the PN532 answers on in I2C mode
constexpr uint32_t NFC_POLL_INTERVAL_MS = 0;      // look again right away: the reader is always listening
// HARDWARE_TEST_MODE only (no Wi-Fi, so no portal lookup): names shown on the
// LCD for tags already registered in the portal. FULL_SYSTEM_MODE uses the portal's names.
struct KnownTag { const char *uid, *name; };
constexpr KnownTag TEST_KNOWN_TAGS[] = {
  {"EXAMPLE1", "Breadboard 1"},
  {"EXAMPLE2", "Breadboard 2"},
  {"EXAMPLE3", "Breadboard 3"},
};
constexpr uint32_t NFC_LCD_HOLD_MS = 3000;     // test mode: how long the scanned item stays on the LCD
// Lid cycle (test mode and FULL_SYSTEM_MODE): it closes LID_HAND_CLEAR_MS after
// the weight changed (item in or out), or after LID_MAX_OPEN_MS whatever happens.
constexpr float    LID_ITEM_MIN_CHANGE_G = 3.0f;   // VERIFY with the lightest item (scale drifts ~1 g)
constexpr uint32_t LID_HAND_CLEAR_MS     = 2000;   // time to take the hand out before the lid closes
constexpr uint32_t LID_MAX_OPEN_MS   = 5000;   // no weight change for this long = close anyway
constexpr uint32_t LID_CHANGE_HOLD_MS    = 300;    // the change must last this long (not a knock)
constexpr float    LID_SETTLE_BAND_G     = 0.5f;   // moves less than this ...
constexpr uint32_t LID_SETTLE_MS         = 500;    // ... for this long = the weight has settled
constexpr uint16_t NFC_READ_TIMEOUT_MS  = 250;    // same as the door (proven value)
constexpr uint32_t NFC_DUPLICATE_MS     = 3000;   // same UID again within this = ignored

// --------------------------------------------------------------- servo -----
// The angles are NOT known. They are set on the real pedal with
//   servo angle <n>       (move, test mode)
//   servo set idle <n>    servo set open <n>   (saved in flash)
// FULL_SYSTEM_MODE refuses to open the lid until both are saved.
constexpr int      SERVO_SAFE_MIN_ANGLE = 0;
constexpr int      SERVO_SAFE_MAX_ANGLE = 180;
constexpr int      SERVO_PULSE_MIN_US   = 500;    // MG90S range used by ESP32Servo
constexpr int      SERVO_PULSE_MAX_US   = 2400;
constexpr uint32_t SERVO_MOVE_MS        = 600;    // VERIFY: time to reach an angle
constexpr int      SERVO_CLOSE_MS       = 2400;   // 0.10.4: the string lets the lid down slowly (600 ms: it slammed)
constexpr int      SERVO_OPEN_MAX_MS    = 3000;   // longest opening / closing time that can be set
constexpr int      SERVO_OPEN_MS        = 900;    // 0.10.4 (29 Dec, MG996R pulls the lid with a string): video of the 700 ms move: lid stuck for
                                                  // 0.4 s, then flew open in 0.3 s. (0 = one direct move, needed with the old pedal linkage)
constexpr float    SERVO_LOOSE_DEG      = 78.6f;  // the lid leaves its seat here (log and video, 30 Dec); followed by itself afterwards
constexpr float    SERVO_LAND_DEG       = 4.5f;   // closing: slow for the last degrees ...
constexpr float    SERVO_LAND_DEG_S     = 6.0f;   // ... at this speed
constexpr int      SERVO_RELAX_DEG      = 5;      // 0.10.5: with the lid open, back off this much (5 with open = 66, 3 with open = 70). Video 29 Dec: LCD letters are back
                                                  // after about 5 deg, the lid starts to fall only after about 9 deg
constexpr int      SERVO_RELAX_MAX_DEG  = 10;
constexpr uint32_t SERVO_RELAX_MS       = 500;
constexpr int      SERVO_PWM_BITS       = 16;     // pulse resolution: 0.3 us; the library default of 10 bits is 19.5 us = 1.9 deg
constexpr int      SERVO_PUSH_MAX_DEG   = 8;      // lid still shut after the move: go on by at most this much
constexpr uint32_t SERVO_PUSH_MS        = 250;    // ... 2 deg in this time
constexpr uint32_t SERVO_PUSH_WAIT_MS   = 250;    // ... after waiting this long
                                                  // stick-slipped on the pedal spring; serial log showed no brown-out)
constexpr uint32_t SERVO_FRAME_MS       = 20;     // one new angle per servo pulse (50 Hz): smaller steps only make it stutter      // opening (2026-11-17): 1 deg per step (90 deg = ~0.35 s; 8 ms was "quite slow").
                                                  // Was one jump at full speed: the MG90S stuttered ("steps") under the pedal load.
constexpr uint32_t SERVO_MAX_HOLD_MS    = 15000;  // never hold the pedal longer than this
constexpr uint32_t OPEN_HOLD_MS         = 8000;   // VERIFY: lid kept open for the item

// ---------------------------------------------------------- reed / lid -----
constexpr int      REED_LEVEL_WHEN_CLOSED = LOW;  // VERIFY: magnet at the reed when the lid is closed
constexpr uint32_t REED_DEBOUNCE_MS       = 50;
constexpr uint32_t LID_OPEN_TIMEOUT_MS    = 7000; // reed must show OPEN after the move (longest move 3 s + 4 small pushes)
constexpr uint32_t LID_CLOSE_TIMEOUT_MS   = 8000; // and CLOSED after the release

// ---------------------------------------------------------------- RFID -----
// The old RFID reader's model, interface, voltage, pins, range and multi-tag
// ability are UNKNOWN. Nothing is assumed: with RFID_NONE the firmware
// compiles and runs without it, and reports RFID_DISABLED.
// To add the reader once identified: see src/RFIDManager.h ("Adding a reader").
#define RFID_NONE 0
#define RFID_READER_MODEL RFID_NONE
constexpr int      RFID_PIN_A = -1, RFID_PIN_B = -1, RFID_PIN_C = -1, RFID_PIN_D = -1;  // unknown
constexpr uint32_t RFID_INVENTORY_WINDOW_MS = 1500;  // VERIFY: read repeatedly for this long, union of tags

// ------------------------------------------------------- network/portal ----
// The portal's REAL endpoints (backend/app/api/routes/reusable.py and
// access.py). Paths live here so they can change without touching the code.
const char *const BACKEND_HOST = "192.168.1.200";   // the laptop on the Smart_Lab router
constexpr uint16_t BACKEND_PORT = 8000;
const char *const PATH_HEARTBEAT      = "/api/access/heartbeat";
const char *const PATH_NFC_SCAN       = "/api/reusable/scan";
const char *const PATH_RETURN_DONE    = "/api/reusable/complete";
const char *const PATH_CHECKOUT_DONE  = "/api/reusable/checkout-complete";
const char *const PATH_WEIGHT_CHANGE  = "/api/reusable/weight-change";
constexpr uint32_t UNEXPLAINED_QUIET_MS = 10000;   // drift tracking starts this long after a cycle
const char *const PATH_LID            = "/api/reusable/lid";   // 0.13: lid opened / closed by hand
const char *const PATH_COMMAND_NEXT   = "/api/access/commands/next";        // ?device_uid=
const char *const PATH_COMMAND_STATUS = "/api/access/commands/%ld/progress";
const char *const PATH_RFID_INVENTORY = "";   // no portal endpoint yet: inventories are only logged

const char *const DEVICE_ID = "REUSE_BIN_1";
const char *const LAB_ID    = "LAB_01";       // Robotics Lab (the breadboards are lab 1 items)
const char *const FIRMWARE_VERSION = "reuse-mod-0.13.4";  // 0.13 (30 Dec): scale read all the time by its own task, a frozen scale is noticed, every weight change goes to LCD and portal, alarm when the lid is opened by hand, motor steps on their own timer; 0.10.7 (30 Dec): slows down when the lid sensor says the lid is loose; 0.10.6 (29 Dec): repeats the result of a take / return on a bad network; 0.10.5 (29 Dec): backs off a little while the lid is open (LCD letters stay visible); 0.10.4 (29 Dec): smooth lid (fine steps, soft start and stop, slow closing); 0.10.3 (29 Dec): gradual opening, time adjustable; 0.10.2 (29 Dec): weighs also when the lid did not close; 0.10.1 (29 Dec): renews a stale Wi-Fi connection; 0.10: 4 g change threshold; 0.9 (29 Nov): weight in the heartbeat; 0.8: guided tag enrolment (ENROLL_TAG); 0.7: idle drift tracking, no heartbeat while the servo moves; 0.6: portal TARE, HX711 reset rate limit;   // 0.2: smooth opening sweep, Wi-Fi sleep off; 0.3 (17 Nov): faster sweeps
// Fixed address on the Smart_Lab router (as the old bin firmware: .154).
#define USE_STATIC_IP 1
constexpr uint8_t STATIC_IP[4] = {192, 168, 1, 154}, GATEWAY_IP[4] = {192, 168, 1, 1},
                  SUBNET_MASK[4] = {255, 255, 255, 0};
constexpr uint32_t WIFI_RETRY_MS     = 10000;
constexpr int8_t   WIFI_TX_QUARTER_DBM = 78;      // sending power in quarter dBm (78 = 19.5 dBm, full)
constexpr uint8_t  LINK_FAILS_IN_ROW   = 4;       // no answer this often in a row ...
constexpr uint8_t  LINK_FAILS_OF_10    = 5;       // ... or this often in the last 10 requests: renew the Wi-Fi connection
constexpr uint32_t LINK_RENEW_FIRST_MS = 60000;   // pause before the next renewal, doubled each time without success
constexpr uint32_t LINK_RENEW_MAX_MS   = 600000;
constexpr uint32_t HTTP_TIMEOUT_MS   = 3000;
constexpr uint32_t RESULT_RETRY_MS   = 30000;   // 0.10.6: the result of a lid cycle is repeated this long when the portal does not answer
constexpr uint32_t HEARTBEAT_MS      = 30000;
constexpr uint32_t COMMAND_POLL_MS   = 2000;
constexpr uint32_t CHECKOUT_SCAN_TIMEOUT_MS = 60000;  // take the item, then scan it within this
// Wi-Fi name/password and this bin's own device key: src/secrets.h
// (gitignored; copy secrets.example.h). Never in this file.
