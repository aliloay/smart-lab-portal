// ===========================================================================
// SMART LAB - CONSUMABLE BIN NODE (Robotics Lab, System 3)      ESP32 #2
// ===========================================================================
// One weighing bin: removable bin -> plate -> 1 kg load cell -> fixed base.
// HX711 -> ESP32 -> 16x2 I2C LCD, and over Wi-Fi to the portal:
//   - STABLE masses           POST /api/inventory/measurements
//   - heartbeat every 30 s    POST /api/access/heartbeat
// The portal turns stable mass steps into withdrawals/refills and, once the
// bin's calibration (empty-bin mass, unit mass) has been MEASURED and
// entered, estimates the quantity; it replies with it for the LCD.
//
// Two calibrations, kept apart:
//   1. Load cell (here, Serial commands, stored in flash):
//        tare        - platform empty -> zero
//        cal <g>     - a known reference mass on the platform -> scale
//        factor <n>  - the scale (counts per gram) typed in, when it is already known
//        show        - current raw / scale / mass
//        avg <n>     - mean and spread of n raw samples (known-mass tests)
//        stream      - toggle: every HX711 sample as "CSV,lc,..." (noise,
//                      drift, settling, step response); portal reporting
//                      pauses while streaming so test loads are not stock
//   2. Bin (in the portal, Inventory): empty-bin mass, unit mass, noise.
// Every reading / send / HTTP round trip / Wi-Fi change is also printed as a
// "CSV,..." line (tools/bringup/README.md) for the measurement log.
// This firmware reports the mass on the PLATFORM in grams (bin included).
//
// The filter and the weighing rules (bin-0.9) were chosen on recorded samples of this scale: eight lifts of
// two glasses and 75 s of the empty platform, 30 Dec 2026.
// ===========================================================================
#include <WiFi.h>
#include <esp_wifi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <Preferences.h>
#include "HX711.h"
#include <algorithm>

#include "secrets.h"        // WIFI_SSID, WIFI_PASS, DEVICE_KEY (gitignored)

// --- network ------------------------------------------------------------------
const char *BACKEND_IP = "192.168.1.200";
constexpr uint16_t BACKEND_PORT = 8000;
// BENCH = the bring-up bench (home); its data stays apart from the lab's.
// Set "LAB_01" when the bin is installed in the Robotics Lab.
const char *LAB_ID    = "LAB_01";      // Robotics Lab (was BENCH, which the portal does not have)
const char *DEVICE_ID = "BIN_NODE_1";
const char *BIN_CODE  = "BIN-R10K";            // must exist in the portal (Inventory)
const char *FIRMWARE  = "bin-0.9.1";    // 0.9.1 (2026-12-30): a glass that comes back is weighed against the empty platform just before; 0.9 (2026-12-30): calm display, creep and drift kept apart; 0.8 (2026-12-30): a renewed connection is not started twice; 0.7 (2026-12-29): renews a stale Wi-Fi connection; 0.4: portal "Zero scale"; 0.5 (2026-11-17): Wi-Fi modem sleep off;
                                        // 0.6 (2026-11-20): guided calibration - LCD lines from the portal
const IPAddress LOCAL_IP(192, 168, 1, 153), GATEWAY(192, 168, 1, 1),
                SUBNET(255, 255, 255, 0);

// --- pins -----------------------------------------------------------------------
constexpr uint8_t HX_DT_PIN  = 32;   // same wiring as the reusable bin
constexpr uint8_t HX_SCK_PIN = 33;
constexpr uint8_t I2C_SDA = 21, I2C_SCL = 22;   // LCD

// --- measurement (small parts: resistors, LEDs, capacitors) ---------------------
// Per HX711 sample (~11/s): median of the last 5 (drops spikes) -> mean of the last AVG_N. A jump of more than
// STEP_RESET_G restarts the mean, so the scale answers at once.
// The portal and the display get only the ACCEPTED weight. It is taken once, when the load has settled, and then stands
// still until parts are really moved. Why: a load cell keeps creeping after every change of load. Measured on this scale:
// 0.1-0.2 g in the 20 s after the glass is put on and up to 0.35 g after it is taken off, but one resistor weighs 0.2 g.
//   - Creep (the first CREEP_MS after a new load) is remembered beside the weight and never touches the zero, so the next
//     weighing starts from the same zero. The first settled value is always compared with a first settled value.
//   - Drift (everything slow after that) moves the zero, at most DRIFT_RATE_G_PER_S. Both also hold for the empty platform.
//   - A glass put on the platform is weighed against the platform as it was just before (bin-0.9.1). Measured: after two
//     minutes under the glass the empty platform still showed 0.53 g and the empty glass 147.49 g; the difference,
//     147.0 g, is its real weight. Without this step two resistors taken out in the hand were not seen.
//   - A glass that comes back within KEEP_LIFT_G of its last weight is the same glass with the same parts.
constexpr float    MAX_LOAD_G      = 1000.0;    // load cell rated capacity; not its calibration factor
constexpr uint8_t  MEDIAN_N        = 5;         // spike filter
constexpr uint8_t  AVG_N           = 20;        // ~1.8 s of samples
constexpr uint8_t  SETTLE_N        = 17;        // this many means in a row (~1.5 s) ...
constexpr float    SETTLE_G        = 0.10;      // ... this close together = settled
constexpr float    STEP_RESET_G    = 0.5;
constexpr uint8_t  FAST_N          = 8;         // the last samples alone show first that parts were moved
constexpr float    MOVED_G         = 0.12;      // ... by at least this (one resistor 0.2 g; noise of 8 samples ~0.015 g)
constexpr float    KEEP_G          = 0.13;      // settles this close to the last weight = only touched
constexpr float    KEEP_LIFT_G     = 0.14;      // the same after the glass was off the scale
constexpr float    QUICK_LIFT_SHARE = 0.8;     // glass back before the empty platform had settled: this share of its creep is left (estimate)
constexpr float    NEW_LOAD_G      = 20.0;      // a change this big = another load: its creep starts now
constexpr float    CONTAINER_G     = 60.0;      // a container weighs at least this
constexpr float    EMPTY_G         = 0.30;      // the empty platform may be this far from zero (creep) and still shows 0.0
constexpr float    EMPTY_SHARE     = 0.15;      // after the container is taken off, less than this share of it = platform empty
constexpr float    ZERO_SNAP_G     = 1.0;       // farther than this from zero while empty = the zero is wrong: set it anew
constexpr float    NEGATIVE_MAX_G  = 60.0;      // nothing weighs less than nothing: -0.3 to -60 g is always a wrong zero
constexpr uint32_t CREEP_MS        = 45000;
constexpr float    CREEP_MAX_G     = 1.00;
constexpr float    CREEP_RATE_G_PER_S = 0.05;
constexpr float    DRIFT_RATE_G_PER_S = 0.010;  // measured drift: up to 0.16 g/min = 0.003 g/s
constexpr float    SEND_DELTA_G    = 0.05;      // report a weight that changed by this much at once
// Zero: at power-on (after BOOT_SETTLE_MS) a reading below BOOT_ZERO_MAX_G is drift and becomes the new zero; above it,
// items are on the platform and the saved zero is kept (zeroing would hide them). A restart keeps the last saved weight
// when the power-on reading is within RESTART_KEEP_MAX_G of it (creep while off); a bigger difference is a real change.
// Trade-off (owner's choice): one part taken while the bin is OFF is not seen; "Set as stock" in the portal corrects it.
constexpr uint32_t BOOT_SETTLE_MS  = 4000;
constexpr float    BOOT_ZERO_MAX_G = 2.0;
constexpr float    RESTART_KEEP_MAX_G = 0.30;   // ~1.5 resistors
constexpr uint32_t MASS_SAVE_MIN_MS   = 60000;  // flash write at most once a minute ...
constexpr float    MASS_SAVE_DELTA_G  = 0.05;   // ... and only when the weight or the zero moved this much
// Display: only changed lines are written and the screen is never cleared, so nothing blinks.
constexpr uint32_t WEIGHING_SMALL_MS = 4000;    // a touch or a few parts: the old text stays this long ...
constexpr uint32_t WEIGHING_BIG_MS   = 300;     // ... after a big change "Weighing..." comes at once
constexpr uint32_t KEEPALIVE_MS    = 1000;      // or every 1 s: the portal books a change once two readings agree
constexpr uint32_t HEARTBEAT_MS    = 30000;
constexpr uint32_t HTTP_TIMEOUT_MS = 2500;
// Stale connection (bin-0.7). Measured on 29 Dec 2026: the link says "connected" with a strong signal (-36 dBm), but
// 7 of 8 pings and most requests get no answer; a restart cured it at once. So: no answer LINK_FAILS_IN_ROW times in a
// row, or LINK_FAILS_OF_10 times in the last ten -> radio off and on again. The pause doubles while it does not help.
constexpr uint8_t  LINK_FAILS_IN_ROW   = 3;
constexpr uint8_t  LINK_FAILS_OF_10    = 5;
constexpr uint32_t LINK_RENEW_FIRST_MS = 60000;
constexpr uint32_t LINK_RENEW_MAX_MS   = 600000;

HX711 scale;
Preferences prefs;
LiquidCrystal_I2C *lcd = nullptr;
uint8_t lcdAddr = 0;

float    scaleFactor = 0;          // counts per gram; 0 = not calibrated
long     zeroOffset  = 0;
float    massG = NAN;              // the filtered reading, moving (log, "show")
float    shownG = NAN;             // the ACCEPTED weight: what the display and the portal get
long     medBuf[MEDIAN_N]; uint8_t medN = 0, medI = 0;
double   avgBuf[AVG_N];    uint8_t avgN = 0, avgI = 0;        // medians, in counts (so a moved zero needs no new samples)
double   winBuf[SETTLE_N]; uint8_t winN = 0, winI = 0;        // the last means, in counts
bool     stable = false;           // settled: shownG is the weight now
uint32_t unstableSince = 0;        // when the load began to move
float    creepG = 0, creepOld[2] = {0, 0};                    // reading minus accepted weight; as it was 1 and 2 s ago
uint32_t creepOldMs = 0;
uint32_t loadMs = 0;               // when this load settled first (creep counts from here)
float    beforeG = NAN;            // the last container weight before the platform was emptied
bool     wasOff = false;           // the container left the platform since the last settled weight
uint8_t  farN = 0;                 // samples in a row that say "parts were moved"
float    lastSentG = NAN;
uint32_t lastSentMs = 0, lastHeartbeatMs = 0;
bool     netOk = false;
uint8_t  linkFailsRow = 0;         // requests without any answer, in a row
uint16_t linkLast10 = 0;           // the last ten requests, one bit each (1 = no answer)
uint32_t linkRenewals = 0, lastRenewMs = 0, renewGapMs = 0;
uint32_t lastSendFailMs = 0;       // last measurement that was not recorded (5 s pause)
bool     streaming = false;        // "stream": raw samples out, portal paused
String   itemName = "";
uint32_t lastSampleMs = 0;         // last HX711 sample (heartbeat "hx711": answering recently)
double   zeroTrimCounts = 0;       // fractional counts not yet moved into zeroOffset
float    savedMassG = NAN, savedCreepG = 0;   // last weight saved in flash (restart reference)
long     savedZero = 0;
long     calZero = 0;              // the zero at the time of the calibration (heartbeat: how far it has moved since)
uint32_t lastMassSaveMs = 0;
const char *bootAnchor = "none";   // what the power-on check did (heartbeat)
long     qtyEst = -1, qtyErr = -1;
bool     qtyFresh = false;         // qtyEst belongs to shownG (false between a new weight and the portal's answer)
uint32_t netFailSince = 0;
// Two display lines from the portal ("lcd1"/"lcd2"): the steps of the guided calibration (bin-0.6), or what it says
// instead of a count ("SCALE IS EMPTY"). Dropped when a reply comes without them, or after OVR_MS.
bool     guided = false;           // the guided calibration is running
String   ovr1 = "", ovr2 = "";
uint32_t ovrMs = 0;
constexpr uint32_t OVR_MS = 15000;

// --- I2C: find the LCD instead of assuming its address --------------------------
void scanI2c() {
  Serial.println("[I2C] Scanning...");
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) {
      Serial.printf("[I2C] Device at 0x%02X\n", a);
      // PCF8574 (0x20-0x27) and PCF8574A (0x38-0x3F) are the usual LCD backpacks.
      bool backpack = (a >= 0x20 && a <= 0x27) || (a >= 0x38 && a <= 0x3F);
      if (backpack && !lcdAddr) lcdAddr = a;
    }
  }
  if (lcdAddr) Serial.printf("[I2C] Using 0x%02X for the LCD\n", lcdAddr);
  else Serial.println("[I2C] No LCD backpack found - running without the display");
}

// Writes a line only when its text changed (and all of it every 30 s, in case the display lost something).
void lcdShow(const String &l1, const String &l2) {
  static String now[2];
  static uint32_t fullMs = 0;
  if (!lcd) return;
  bool full = millis() - fullMs > 30000;
  if (full) fullMs = millis();
  for (uint8_t row = 0; row < 2; row++) {
    String t = (row ? l2 : l1).substring(0, 16);
    while (t.length() < 16) t += ' ';
    if (!full && t == now[row]) continue;
    now[row] = t;
    lcd->setCursor(0, row); lcd->print(t);
  }
}

void drawLcd() {
  static String line2 = "Weighing...";
  uint32_t now = millis();
  if (ovrMs != 0 && now - ovrMs >= OVR_MS) { ovrMs = 0; guided = false; }
  bool big = !stable && !isnan(shownG) && !isnan(massG) && fabs(massG - shownG) > NEW_LOAD_G;
  bool moving = !stable && now - unstableSince > (big || isnan(shownG) ? WEIGHING_BIG_MS : WEIGHING_SMALL_MS);
  if (ovrMs != 0 && (guided || !big)) {
    lcdShow(ovr1, guided && moving ? String("Hold still...") : ovr2);
    return;
  }
  String l1 = itemName.length() ? itemName : String(BIN_CODE);
  if (scaleFactor == 0)            line2 = "NOT CALIBRATED";
  else if (!isnan(massG) && massG > MAX_LOAD_G) line2 = "OVER 1000 g!";
  else if (moving) line2 = wasOff && !isnan(massG) && fabs(massG) < 3 ? "0.0 g" : "Weighing...";
  else if (stable && (qtyFresh || !netOk)) {
    String w = String(fabs(shownG) < 0.05f ? 0.0f : shownG, 1) + " g";       // no "-0.0"
    if (qtyFresh && qtyEst >= 0) {
      String q = String(qtyEst) + " pcs";
      while (q.length() + w.length() < 16) q += ' ';
      w = q + w;
    }
    line2 = w;
  }                                // else: the last text stays until the new weight has its count
  if (netFailSince && now - netFailSince > 10000) {                          // no answer from the portal for 10 s
    while (l1.length() < 16) l1 += ' ';
    l1.setCharAt(15, '!');
  }
  lcdShow(l1, line2);
}

// --- load cell ------------------------------------------------------------------
void loadCalibration() {
  prefs.begin("bin", true);
  scaleFactor = prefs.getFloat("scale", 0);
  zeroOffset  = prefs.getLong("offset", 0);
  savedMassG  = prefs.getFloat("mass", NAN);
  savedCreepG = prefs.getFloat("creep", 0);
  calZero     = prefs.getLong("calzero", zeroOffset);
  prefs.end();
  savedZero = zeroOffset;
  if (scaleFactor != 0) {
    scale.set_scale(scaleFactor);
    scale.set_offset(zeroOffset);
    Serial.printf("[CAL] Loaded: scale %.3f counts/g, offset %ld\n", scaleFactor, zeroOffset);
  } else {
    Serial.println("[CAL] Not calibrated: 'tare' with the platform empty, then 'cal <grams>'");
  }
}

void saveCalibration() {
  prefs.begin("bin", false);
  prefs.putFloat("scale", scaleFactor);
  prefs.putLong("offset", zeroOffset);
  prefs.end();
}

static long medianRaw() {
  long t[MEDIAN_N];
  memcpy(t, medBuf, sizeof(long) * medN);
  std::sort(t, t + medN);
  return t[medN / 2];
}

// Saved together: the zero as it is now (drift followed) and the weight it gives.
void saveMassReference(float g) {
  prefs.begin("bin", false);
  prefs.putLong("offset", zeroOffset);
  prefs.putFloat("mass", g);
  prefs.putFloat("creep", creepG);
  prefs.end();
  savedMassG = g; savedCreepG = creepG; savedZero = zeroOffset;
  lastMassSaveMs = millis();
}

void shiftZero(double counts) {
  zeroTrimCounts += counts;
  long whole = (long)zeroTrimCounts;
  if (whole) { zeroOffset += whole; zeroTrimCounts -= whole; scale.set_offset(zeroOffset); }
}

void resetFilter() {
  medN = medI = avgN = avgI = winN = winI = farN = 0;
  if (stable || !unstableSince) unstableSince = millis();
  stable = false;
}

// Mean of the last n medians, in counts.
static double meanOfLast(uint8_t n) {
  double sum = 0;
  for (uint8_t i = 1; i <= n; i++) sum += avgBuf[(avgI + AVG_N - i) % AVG_N];
  return sum / n;
}

static void keepLast(uint8_t n) {              // forget all but the newest n medians
  double t[AVG_N];
  n = min(n, avgN);
  for (uint8_t i = 0; i < n; i++) t[i] = avgBuf[(avgI + AVG_N - n + i) % AVG_N];
  memcpy(avgBuf, t, sizeof(double) * n);
  avgN = n; avgI = n % AVG_N;
  winN = winI = 0;
}

static float toGrams(double counts) { return (counts - (double)zeroOffset - zeroTrimCounts) / scaleFactor; }
static float limitTo(float x, float top) { return x > top ? top : (x < -top ? -top : x); }

void startLoad(uint32_t now, float g, float creep) {
  shownG = g; creepG = creep; loadMs = now;
}

// The load has settled at m: is it the old weight, a few parts more or less, another load, or the empty platform?
void accept(uint32_t now, float m) {
  float old = shownG;
  bool hadContainer = !isnan(old) && old >= CONTAINER_G;
  const char *what = "";
  if (isnan(old) || (wasOff && hadContainer) || fabs(m - (old + creepG)) > NEW_LOAD_G) {
    bool lifted = wasOff && hadContainer;
    float ref = lifted ? old : beforeG;
    float n = m - (lifted ? QUICK_LIFT_SHARE * creepG : creepG);        // against the platform just before this load
    if (fabs(m) < EMPTY_G || (m < 0 && m > -NEGATIVE_MAX_G) || (hadContainer && fabs(m) < EMPTY_SHARE * old)) {
      if (hadContainer) beforeG = old;
      if (fabs(m) > ZERO_SNAP_G) { shiftZero(m * scaleFactor); startLoad(now, 0, 0); what = "zeroed"; }
      else { startLoad(now, 0, m); what = "empty"; }
    } else if (!isnan(ref) && fabs(n - ref) <= KEEP_LIFT_G) { startLoad(now, ref, m - ref); what = "same"; }
    else { startLoad(now, n, m - n); what = "load"; }
  } else {
    float n = m - creepG;                      // the platform still holds the creep of this load
    if (old == 0 && fabs(n) < EMPTY_G) creepG = m;
    else if (fabs(n - old) > KEEP_G) {
      if (n < -EMPTY_G) { shiftZero(m * scaleFactor); startLoad(loadMs, 0, 0); what = "zeroed"; }
      else { shownG = fabs(n) < EMPTY_G ? 0 : n; what = "change"; }
    }
  }
  wasOff = false; stable = true; farN = 0;
  creepOld[0] = creepOld[1] = creepG; creepOldMs = now;
  if (isnan(old) || shownG != old) qtyFresh = false;
  if (*what) Serial.printf("CSV,weight,%lu,%s,%.3f,%.3f,%ld\n", (unsigned long)now, what, m, shownG, zeroOffset);
}

// One HX711 sample -> filtered grams -> accepted weight. Non-blocking: returns at once when no
// new sample is ready (the HX711 makes ~11 per second).
void readScale() {
  if (!scale.is_ready()) return;
  long raw = scale.read();
  uint32_t now = millis();
  float dt = lastSampleMs ? min(1.0f, (now - lastSampleMs) / 1000.0f) : 0;
  if (raw == -1 || raw == 0 || raw == 8388607 || raw == -8388608) return;    // not a measurement (HX711 stuck or wire off)
  lastSampleMs = now;
  medBuf[medI] = raw; medI = (medI + 1) % MEDIAN_N; if (medN < MEDIAN_N) medN++;
  if (scaleFactor == 0) return;
  double r = medianRaw();
  if (avgN > 0 && fabs(r - meanOfLast(avgN)) > STEP_RESET_G * fabs(scaleFactor)) { avgN = avgI = 0; winN = winI = 0; }
  avgBuf[avgI] = r; avgI = (avgI + 1) % AVG_N; if (avgN < AVG_N) avgN++;
  double mean = meanOfLast(avgN);
  winBuf[winI] = mean; winI = (winI + 1) % SETTLE_N; if (winN < SETTLE_N) winN++;
  massG = toGrams(mean);

  static uint32_t lastLog = 0;
  if (now - lastLog >= 500) {
    lastLog = now;
    Serial.printf("CSV,mass,%lu,%.3f,%.2f,%d\n", (unsigned long)now, massG, shownG, stable ? 1 : 0);
  }
  if (massG > MAX_LOAD_G) {
    if (stable) { stable = false; unstableSince = now; }
    static uint32_t lastOver = 0;
    if (now - lastOver > 1000) {
      lastOver = now;
      Serial.printf("[SCALE][OVERLOAD] %.2f g exceeds the %.0f g cell rating; not reporting\n", massG, MAX_LOAD_G);
    }
    return;
  }
  if (!isnan(shownG) && shownG >= CONTAINER_G && toGrams(r) < shownG / 2) wasOff = true;

  if (!stable) {
    if (avgN < AVG_N || winN < SETTLE_N) return;
    double lo = winBuf[0], hi = winBuf[0];
    for (uint8_t i = 1; i < SETTLE_N; i++) { lo = min(lo, winBuf[i]); hi = max(hi, winBuf[i]); }
    if (hi - lo <= SETTLE_G * fabs(scaleFactor)) accept(now, massG);
    return;
  }
  bool far = avgN < FAST_N || fabs(toGrams(meanOfLast(FAST_N)) - (shownG + creepG)) > MOVED_G;
  farN = far ? farN + 1 : 0;
  if (farN >= 3) {                             // parts were moved: weigh again, with the creep as it was before
    stable = false; unstableSince = now; farN = 0;
    creepG = creepOld[1];
    keepLast(3);
    return;
  }
  float e = massG - (shownG + creepG);
  if (now - loadMs < CREEP_MS) creepG = limitTo(creepG + limitTo(e, CREEP_RATE_G_PER_S * dt), CREEP_MAX_G);
  else shiftZero(limitTo(e, DRIFT_RATE_G_PER_S * dt) * scaleFactor);
  if (now - creepOldMs >= 1000) { creepOldMs = now; creepOld[1] = creepOld[0]; creepOld[0] = creepG; }
  if (now - lastMassSaveMs >= MASS_SAVE_MIN_MS && now - loadMs >= CREEP_MS &&
      (isnan(savedMassG) || fabs(shownG - savedMassG) >= MASS_SAVE_DELTA_G ||
       fabs((zeroOffset - savedZero) / scaleFactor) >= MASS_SAVE_DELTA_G)) saveMassReference(shownG);
}

// Power-on zero: drift is zeroed, items on the platform are kept.
void bootZero() {
  if (scaleFactor == 0) { Serial.println("[ZERO] Not calibrated - 'tare' empty, then 'cal <grams>'"); return; }
  Serial.printf("[ZERO] Letting the load cell settle %lu ms...\n", (unsigned long)BOOT_SETTLE_MS);
  uint32_t t0 = millis();
  while (millis() - t0 < BOOT_SETTLE_MS) { if (scale.is_ready()) scale.read(); delay(5); }
  if (!scale.wait_ready_timeout(1000)) { Serial.println("[ZERO][FAIL] HX711 not ready"); return; }
  double raw = scale.read_average(30);
  double g = (raw - zeroOffset) / scaleFactor;
  if (g < BOOT_ZERO_MAX_G && g > -NEGATIVE_MAX_G) {
    zeroOffset = lround(raw);
    scale.set_offset(zeroOffset);
    saveCalibration();
    startLoad(millis(), 0, 0);
    if (!isnan(savedMassG) && savedMassG >= CONTAINER_G) beforeG = savedMassG;
    bootAnchor = "empty";
    Serial.printf("[ZERO] Platform empty: %.2f g of drift -> zero (saved)\n", g);
  } else if (!isnan(savedMassG) && fabs(g - savedMassG - savedCreepG) <= RESTART_KEEP_MAX_G) {
    // Same load as before the restart, crept a little: keep the reading (and so the count).
    startLoad(millis() - CREEP_MS, savedMassG, savedCreepG);
    zeroOffset += lround((g - savedMassG - savedCreepG) * scaleFactor);
    scale.set_offset(zeroOffset);
    saveCalibration();
    bootAnchor = "kept";
    Serial.printf("[ZERO] %.2f g at power-on, %.2f g before the restart: %+.2f g of creep corrected "
                  "(reading kept)\n", g, savedMassG, g - savedMassG - savedCreepG);
  } else {
    bootAnchor = isnan(savedMassG) ? "no_reference" : "changed";
    creepG = savedMassG >= CONTAINER_G ? savedCreepG : 0;              // the platform stayed loaded: its creep is still there
    Serial.printf("[ZERO] %.2f g on the platform at power-on: items present - saved zero kept%s\n", g,
                  isnan(savedMassG) ? "" : " (differs from before the restart: kept as measured)");
  }
}

// n raw samples: mean and standard deviation (Welford), raw and in grams.
void averageSamples(int n) {
  double mean = 0, m2 = 0;
  int got = 0;
  for (int i = 0; i < n; i++) {
    if (!scale.wait_ready_timeout(500)) break;
    double x = (double)scale.read();
    got++;
    double d = x - mean;
    mean += d / got;
    m2 += d * (x - mean);
  }
  if (got < 2) { Serial.println("[AVG] HX711 not answering"); return; }
  double sd = sqrt(m2 / (got - 1));
  double g = scaleFactor != 0 ? (mean - zeroOffset) / scaleFactor : NAN;
  double sdg = scaleFactor != 0 ? sd / fabs(scaleFactor) : NAN;
  Serial.printf("CSV,avg,%lu,%d,%.1f,%.1f,%.3f,%.3f\n", (unsigned long)millis(), got, mean, sd, g, sdg);
  Serial.printf("[AVG] %d samples: raw %.1f (sd %.1f) -> %.3f g (sd %.3f g)\n", got, mean, sd, g, sdg);
}

// Zero with the platform empty: the serial `tare` and (bin-0.4) the portal's "Zero scale" button.
void doTare(const char *why) {
  // audit AUD-08 (2026-11-30): HX711::tare()/get_units() wait forever if DOUT sticks HIGH - check first.
  if (!scale.wait_ready_timeout(1000)) { Serial.println("[CAL][FAIL] HX711 not ready - zero not set"); return; }
  scale.set_scale(1);
  scale.tare(20);
  zeroOffset = scale.get_offset();
  if (scaleFactor != 0) scale.set_scale(scaleFactor);
  saveCalibration();
  resetFilter();
  zeroTrimCounts = 0; beforeG = NAN; wasOff = false; qtyFresh = false;
  startLoad(millis(), 0, 0);
  saveMassReference(NAN);              // the old restart reference no longer applies
  Serial.printf("[CAL] Zero set by %s (offset %ld)\n", why, zeroOffset);
}

// The portal asks only after checking the container is off the platform; the node checks again:
// settled and no more than PORTAL_TARE_MAX_G on the platform (so it can never zero a full container).
constexpr float PORTAL_TARE_MAX_G = 60.0;

// A new scale factor: every weight before it was in other grams.
void newScale() {
  scale.set_scale(scaleFactor);
  saveCalibration();
  calZero = zeroOffset;
  prefs.begin("bin", false); prefs.putLong("calzero", calZero); prefs.end();
  resetFilter();
  zeroTrimCounts = 0; beforeG = NAN; wasOff = false; qtyFresh = false;
  shownG = NAN; creepG = 0;
  saveMassReference(NAN);
}

void renewWifi(const char *why);     // network section below
void handleSerial() {
  static String line;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') { if (line.length() < 32) line += c; continue; }
    line.trim();
    if (line == "tare") {
      doTare("serial");
    } else if (line.startsWith("cal ")) {
      float g = line.substring(4).toFloat();
      if (g <= 0 || g > MAX_LOAD_G) {
        Serial.printf("[CAL] Usage: cal <known reference mass in grams, 0 < g <= %.0f>\n", MAX_LOAD_G);
      }
      else if (!scale.wait_ready_timeout(1000)) {   // audit AUD-08: get_units() would wait forever
        Serial.println("[CAL][FAIL] HX711 not ready");
      }
      else {
        scale.set_scale(1);
        float raw = scale.get_units(40);       // counts above zero (4 s average)
        scaleFactor = raw / g;
        newScale();
        Serial.printf("[CAL] %.2f g -> scale %.3f counts/g (saved)\n", g, scaleFactor);
      }
    } else if (line.startsWith("factor ")) {
      float f = line.substring(7).toFloat();
      if (fabs(f) < 100 || fabs(f) > 10000) Serial.println("[CAL] Usage: factor <counts per gram, e.g. -980>");
      else { scaleFactor = f; newScale(); Serial.printf("[CAL] scale %.3f counts/g typed in (saved)\n", scaleFactor); }
    } else if (line == "show") {
      Serial.printf("[CAL] raw %ld, offset %ld (%ld at the calibration), scale %.3f, weight %.2f g, reading %.3f g, creep %.3f g, %s\n",
                    (long)scale.read_average(10), zeroOffset, calZero, scaleFactor, shownG, massG, creepG,   // read_average() is a float here
                    stable ? "settled" : "settling");
    } else if (line == "stream") {
      streaming = !streaming;
      Serial.printf("[STREAM] %s\n", streaming
                    ? "on - every HX711 sample as CSV,lc,<ms>,<raw>,<grams>; portal reporting paused"
                    : "off - portal reporting resumed");
    } else if (line.startsWith("avg ")) {
      averageSamples(constrain(line.substring(4).toInt(), 2, 500));
    } else if (line == "wifi") {
      Serial.printf("[WIFI] %s, RSSI %d dBm, channel %d, renewals %lu, no answer: %u in a row, %d of the last 10\n",
                    WiFi.status() == WL_CONNECTED ? "connected" : "not connected", (int)WiFi.RSSI(), (int)WiFi.channel(),
                    (unsigned long)linkRenewals, linkFailsRow, __builtin_popcount(linkLast10));
    } else if (line == "wifi renew") {
      renewWifi("asked over USB");
    } else if (line == "wifi bg" || line == "wifi bgn") {     // measurement only, back to bgn after a restart
      uint8_t p = WIFI_PROTOCOL_11B | WIFI_PROTOCOL_11G | (line == "wifi bgn" ? WIFI_PROTOCOL_11N : 0);
      Serial.printf("[WIFI] protocol %s: %s\n", line.c_str() + 5, esp_err_to_name(esp_wifi_set_protocol(WIFI_IF_STA, p)));
    } else if (line.length()) {
      Serial.println("[CMD] wifi | wifi renew | wifi bg | wifi bgn | tare | cal <grams> | factor <counts/g> | show | avg <n> | stream");
    }
    line = "";
  }
}

// --- network --------------------------------------------------------------------
uint32_t lastWifiTry = 0;          // last start of a connection; ensureWifi() waits 10 s from here

void startWifi() {
  lastWifiTry = millis();
  WiFi.mode(WIFI_STA);
  // 2026-11-17 lab: modem sleep made every report 100-300 ms slow and lost packets (ping: bins 144-161 ms / 10-50 % loss,
  // master + environment node, which already disable it, 13-14 ms / 0 %). Mains-powered node: keep the radio awake.
  WiFi.setSleep(false);
  WiFi.config(LOCAL_IP, GATEWAY, SUBNET, GATEWAY);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
}

void renewWifi(const char *why) {
  linkRenewals++;
  lastRenewMs = millis();
  Serial.printf("CSV,wifi_renew,%lu,%lu,%s\n", (unsigned long)millis(), (unsigned long)linkRenewals, why);
  WiFi.disconnect(true);           // true = radio off, so the driver starts fresh
  delay(100);
  startWifi();
  linkFailsRow = 0; linkLast10 = 0; lastSendFailMs = 0;
}

// Any HTTP answer, even an error, proves that the link works.
void noteLink(bool answered) {
  linkLast10 = ((linkLast10 << 1) | (answered ? 0 : 1)) & 0x3FF;
  if (answered) { linkFailsRow = 0; renewGapMs = 0; }
  else if (linkFailsRow < 255) linkFailsRow++;
}

void renewIfStale() {
  if (WiFi.status() != WL_CONNECTED) return;      // ensureWifi() handles a link that says it is down
  uint8_t of10 = __builtin_popcount(linkLast10);
  if (linkFailsRow < LINK_FAILS_IN_ROW && of10 < LINK_FAILS_OF_10) return;
  if (renewGapMs && millis() - lastRenewMs < renewGapMs) return;
  renewGapMs = renewGapMs ? min(renewGapMs * 2, LINK_RENEW_MAX_MS) : LINK_RENEW_FIRST_MS;
  char why[48];
  snprintf(why, sizeof why, "%u in a row; %u of the last 10", linkFailsRow, of10);
  renewWifi(why);
}

String post(const char *path, const String &body, int *code) {
  *code = -1;
  if (WiFi.status() != WL_CONNECTED) return "";
  WiFiClient client;
  HTTPClient http;
  if (!http.begin(client, String("http://") + BACKEND_IP + ":" + BACKEND_PORT + "/api" + path)) return "";
  http.setConnectTimeout(HTTP_TIMEOUT_MS);
  http.setTimeout(HTTP_TIMEOUT_MS);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_KEY);
  uint32_t t0 = millis();
  *code = http.POST(body);
  Serial.printf("CSV,http,%lu,%s,%d,%lu\n", (unsigned long)millis(), path, *code,
                (unsigned long)(millis() - t0));
  noteLink(*code > 0);
  String reply = *code == 200 ? http.getString() : String();
  http.end();
  return reply;
}

long jsonLong(const String &s, const char *key) {
  int i = s.indexOf(String("\"") + key + "\":");
  if (i < 0) return -1;
  i += strlen(key) + 3;
  if (s.startsWith("null", i)) return -1;
  return s.substring(i).toInt();
}

String jsonStr(const String &s, const char *key) {
  int i = s.indexOf(String("\"") + key + "\":\"");
  if (i < 0) return "";
  i += strlen(key) + 4;
  int j = s.indexOf('"', i);
  return j > i ? s.substring(i, j) : "";
}

void setNet(bool ok) {
  netOk = ok;
  if (ok) netFailSince = 0;
  else if (!netFailSince) netFailSince = millis() | 1;
}

void sendMass() {
  if (lastSendFailMs != 0 && millis() - lastSendFailMs < 5000) return;  // 5 s backoff on failed POST so HX711 sampling never stalls
  String body = String("{\"device_uid\":\"") + DEVICE_ID + "\",\"readings\":[{\"bin_code\":\"" +
                BIN_CODE + "\",\"mass_g\":" + String(shownG, 2) + "}]}";
  int code;
  String reply = post("/inventory/measurements", body, &code);
  setNet(code == 200);
  if (!netOk) { lastSendFailMs = millis(); Serial.printf("[NET] measurement not recorded (HTTP %d)\n", code); return; }
  lastSendFailMs = 0;
  float sentG = shownG;
  lastSentG = shownG;
  lastSentMs = millis();
  if (reply.indexOf("\"known\":false") >= 0) {
    Serial.printf("[NET] The portal has no bin %s - create it under Inventory\n", BIN_CODE);
    qtyEst = -1; qtyFresh = true;
    return;
  }
  if (reply.indexOf("\"tare\":true") >= 0) {
    if (stable && !isnan(shownG) && fabs(shownG) <= PORTAL_TARE_MAX_G) doTare("portal");
    else Serial.printf("[CAL] Portal zero refused: %.2f g, %s\n", shownG, stable ? "too heavy" : "settling");
  }
  itemName = jsonStr(reply, "item_name");
  String o1 = jsonStr(reply, "lcd1");
  if (o1.length()) { ovr1 = o1; ovr2 = jsonStr(reply, "lcd2"); ovrMs = millis() | 1; }
  else ovrMs = 0;
  guided = ovrMs != 0 && reply.indexOf("\"calibrating\":true") >= 0;
  qtyEst = jsonLong(reply, "qty_est");
  qtyErr = jsonLong(reply, "qty_err");
  qtyFresh = sentG == shownG;
  String tx = jsonStr(reply, "transaction");
  Serial.printf("CSV,sent,%lu,%.3f,%ld,%s\n", (unsigned long)millis(), sentG, qtyEst, tx.c_str());
  Serial.printf("[BIN] %.2f g sent%s%s\n", sentG,
                qtyEst >= 0 ? (String(" ~") + qtyEst + " pcs").c_str() : "",
                tx.length() ? (String(" -> ") + tx).c_str() : "");
}

void sendHeartbeat() {
  String body = String("{\"device_uid\":\"") + DEVICE_ID + "\",\"lab_id\":\"" + LAB_ID +
                "\",\"device_type\":\"SENSOR_NODE\",\"firmware_version\":\"" + FIRMWARE +
                "\",\"ip_address\":\"" + WiFi.localIP().toString() + "\",\"components\":{" +
                // answering recently - is_ready() alone is false most of the time, because every
                // sample is read the moment it is ready (it reported false while weighing fine)
                "\"hx711\":" + (lastSampleMs && millis() - lastSampleMs < 2000 ? "true" : "false") +
                ",\"uptime_s\":" + String(millis() / 1000) +
                ",\"boot_reading\":\"" + bootAnchor + "\"" +
                ",\"zero_counts\":" + String(zeroOffset) + ",\"counts_per_g\":" + String(scaleFactor, 2) +
                ",\"zero_moved_g\":" + String(scaleFactor != 0 ? (zeroOffset - calZero) / scaleFactor : 0.0f, 1) +
                ",\"calibrated\":" + (scaleFactor != 0 ? "true" : "false") +
                ",\"lcd\":" + (lcd ? "true" : "false") + "}}";
  int code;
  post("/access/heartbeat", body, &code);
  setNet(code == 200);
  Serial.printf("CSV,link,%lu,%d,%lu\n", (unsigned long)millis(), (int)WiFi.RSSI(), (unsigned long)linkRenewals);
  lastHeartbeatMs = millis();
}

// Logs every connect / disconnect (reconnect behaviour and time).
void logWifi() {
  static bool was = false;
  bool now = WiFi.status() == WL_CONNECTED;
  if (now == was) return;
  was = now;
  if (now) Serial.printf("CSV,wifi,%lu,connected,%d\n", (unsigned long)millis(), (int)WiFi.RSSI());
  else     Serial.printf("CSV,wifi,%lu,disconnected,0\n", (unsigned long)millis());
}

void ensureWifi() {
  logWifi();
  if (WiFi.status() == WL_CONNECTED || millis() - lastWifiTry < 10000) return;
  lastWifiTry = millis();
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASS);
}

// ---------------------------------------------------------------------------
void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n=== SMART LAB - CONSUMABLE BIN NODE (System 3) ===");
  Serial.printf("firmware %s, device %s, lab %s, bin %s\n", FIRMWARE, DEVICE_ID, LAB_ID, BIN_CODE);
  // Initialize and tare the scale before the optional LCD. A display or I2C
  // issue must not prevent the load cell from starting and reporting readings.
  Serial.printf("[SCALE] Starting HX711 on DT=%u, SCK=%u\n", HX_DT_PIN, HX_SCK_PIN);
  // Match the reusable bin: do not reset here. HX711's default reset reads a
  // sample with no timeout and can freeze startup before the LCD is refreshed.
  scale.begin(HX_DT_PIN, HX_SCK_PIN, true, false);
  pinMode(HX_DT_PIN, INPUT_PULLUP);    // as on the reusable bin: a missing HX711 never looks ready
  Serial.println("[SCALE] HX711 begin returned");
  loadCalibration();
  bootZero();
  resetFilter();

  Wire.begin(I2C_SDA, I2C_SCL);
  scanI2c();
  if (lcdAddr) {
    lcd = new LiquidCrystal_I2C(lcdAddr, 16, 2);
    Serial.println("[LCD] Initializing display at detected address");
    lcd->init();
    lcd->backlight();
    Serial.println("[LCD] Display initialized");
  }
  drawLcd();

  startWifi();
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) delay(250);
  Serial.printf("[WIFI] %s\n", WiFi.status() == WL_CONNECTED
                ? WiFi.localIP().toString().c_str() : "not connected yet - will retry");
}

void loop() {
  static uint32_t lastDraw = 0;
  ensureWifi();
  handleSerial();
  if (streaming) {                 // measurement mode: raw samples only
    if (scale.is_ready()) {
      long raw = scale.read();
      lastSampleMs = millis();
      float g = scaleFactor != 0 ? (raw - zeroOffset) / scaleFactor : NAN;
      Serial.printf("CSV,lc,%lu,%ld,%.3f\n", (unsigned long)millis(), raw, g);
    }
    if (lastHeartbeatMs == 0 || millis() - lastHeartbeatMs > HEARTBEAT_MS) sendHeartbeat();
    if (millis() - lastDraw > 1000) { lastDraw = millis(); lcdShow(BIN_CODE, "STREAMING"); }
    return;
  }
  readScale();
  if (lastHeartbeatMs == 0 || millis() - lastHeartbeatMs > HEARTBEAT_MS) sendHeartbeat();
  if (stable && !isnan(shownG) &&
      (isnan(lastSentG) || fabs(shownG - lastSentG) >= SEND_DELTA_G || millis() - lastSentMs > KEEPALIVE_MS)) {
    sendMass();
  }
  renewIfStale();
  if (millis() - lastDraw > 250) { lastDraw = millis(); drawLcd(); }
}
