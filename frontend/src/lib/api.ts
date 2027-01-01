/**
 * Typed API client.
 *
 * The token lives in memory and in sessionStorage, not localStorage:
 * sessionStorage is cleared when the tab closes, which is the right default
 * for something that controls physical access to a room.
 */

import { AnswerParts, foldLine, freshStream } from './answer'

export type Role = 'STUDENT' | 'LAB_STAFF' | 'ADMIN'
export type BookingStatus =
  | 'PENDING' | 'CONFIRMED' | 'CANCELLED' | 'REJECTED' | 'COMPLETED'
export type AuthMethod = 'RFID' | 'QR' | 'FINGERPRINT' | 'FACE' | 'PORTAL'
export type SessionEndReason =
  | 'EXIT_RECORDED' | 'BOOKING_ENDED' | 'DOOR_NOT_OPENED' | 'SUPERSEDED'
  | 'NO_EXIT_TIMEOUT'
export type IssueCategory =
  | 'DAMAGED' | 'MISSING' | 'MALFUNCTION' | 'MAINTENANCE' | 'SAFETY'
  | 'SOFTWARE' | 'NETWORK' | 'ACCESS_CONTROL' | 'OTHER'
export type IssueSeverity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
export type IssueStatus =
  | 'OPEN' | 'ACKNOWLEDGED' | 'IN_PROGRESS' | 'WAITING_FOR_PARTS'
  | 'RESOLVED' | 'CLOSED' | 'REJECTED'
export type PhotoStage = 'REPORT' | 'BEFORE' | 'AFTER'

export interface User {
  id: number
  email: string
  /** sign-in name, firstname.lastname; null until an administrator gives one (2026-10-20) */
  username?: string | null
  full_name: string
  role: Role
  is_active: boolean
  auth_subject: string | null
  student_id: string | null
  department: string | null
  created_at?: string | null
  fingerprint_enrolled_at?: string | null
  face_enrolled_at?: string | null
  /** a self-signup still awaiting the first admin approval (inactive, never edited/removed) */
  pending_approval?: boolean
}

export interface AccessSetupItem {
  key: 'identity' | 'fingerprint' | 'face'
  label: string; done: boolean; how: string
  value?: string | null; at?: string | null
}
/** One lab on the wall screen (/monitor). null = never reported. */
export interface MonitorTile {
  lab_id: number; code: string; name: string; has_door: boolean
  state: 'OK' | 'WARN' | 'ALERT'
  controller_online: boolean | null; camera_online: boolean | null
  door_closed: boolean | null; locked: boolean | null; faults: string[]
  people: { name: string | null; role: Role | null; since: string }[]
  /** Head count per role, e.g. { STUDENT: 2, LAB_STAFF: 1 }. */
  people_by_role: Partial<Record<Role, number>>
  /** Someone inside or booked right now. */
  in_use: boolean
  booking: { name: string | null; until: string } | null
  next_booking_at: string | null
  alerts: { severity: 'INFO' | 'WARNING' | 'CRITICAL'; title: string; at: string; count: number }[]
  alert_count: number
  last_event: { type: string; result: string | null; who: string | null;
                reason: string | null; at: string } | null
  environment: Partial<Record<'temperature' | 'humidity', { value: number; unit: string; at: string }>>
  /** Active hazard states: smoke, flame, water_leak, emergency. */
  hazards: string[]
  /** Environment node reporting? null = the lab has none. */
  env_online: boolean | null
  motion: boolean
  /** The lab's fixed security camera (tools/security_vision); null = none. */
  security_camera: SecurityCameraTile | null
  /** Set by an administrator from the Emergency tab; null = none. */
  emergency: EmergencyState | null
}

export interface EmergencyState {
  door_mode: 'NORMAL' | 'UNLOCKED' | 'LOCKDOWN'; door_until: string | null; door_remaining_s: number | null
  message: string; message_until: string | null; alarm: boolean; speak: boolean; version: number; active: boolean
  updated_at: string
}
/** A lab's emergency message / alarm, for every signed-in screen (GET /emergency/active). */
export interface EmergencyBroadcast {
  lab_id: number; lab_code: string; message: string; speak: boolean; alarm: boolean
  version: number; active: boolean; at: string | null
}
export interface EmergencyLab extends EmergencyState {
  lab_id: number; code: string; name: string; has_door: boolean; controller_online: boolean | null
  door_closed: boolean | null; lock_released: boolean | null; applied: boolean; updated_by: string | null
}
export interface EmergencyAction {
  door?: 'NORMAL' | 'UNLOCKED' | 'LOCKDOWN'; minutes?: number | null
  message?: string; message_minutes?: number | null; alarm?: boolean; speak?: boolean
}

export interface SecurityCameraTile {
  device_id: number; online: boolean | null; source_ok: boolean | null
  /** People the camera sees now, and how many of them it could not name. */
  people: number | null; unknown: number | null
  /** source: how the name was given; entered = false: named by face, no door entry yet (on hold). */
  named: { label: string; name: string; role: Role | null; source?: 'door' | 'face' | 'peer' | 'desk' | 'look' | null; entered?: boolean
           /** door and face agree */ verified?: boolean; /** the face says this other person */ face?: string | null
           /** identity.py: evidence state + confidence (0-1) of this name */
           track_id?: number; identity_state?: string; confidence?: number; named_by?: string | null }[]
  /** People inside per the door. */
  inside: number
  open_events: number
  /** 2026-11-11: one line per tracked person for the live bar (who, top colour, posture, nearest mapped box). */
  activity?: { track_id: number; label: string | null; who: string; colour: string | null; posture: string
               near: string | null; named: boolean; text: string
               /** 2026-11-17: one number per unnamed person on BOTH cameras; at = seated at that box; size = box height 0-1 */
               lab_no?: number | null; at?: boolean; size?: number; hint?: string | null; partial?: boolean;
               pose_visibility?: Record<string, { state: 'OBSERVED' | 'OCCLUDED' | 'PREDICTED' | 'OUT_OF_FRAME';
                                                  confidence: number; xy?: [number, number] }> }[]
}
export interface SecurityCamera extends SecurityCameraTile {
  device_uid: string; name: string; lab_id: number; lab_code: string | null
  last_seen_at: string | null; fps: number | null
  zones: { id: number; name: string; status: 'LEARNING' | 'OK' | 'IN_USE' | 'CHANGED' | 'MOTION'; score: number }[]
  /** Seen by the camera (red door leaf in the door box); null = no door box / offline. */
  door_open?: boolean | null
  /** Measured camera pipeline timings (tools/security_vision/latency.py); null until reported. */
  metrics?: Record<string, number | null> | null
  // 2026-11-12: startup box alignment (camera service), null when offline / not reported
  calibration?: { state: 'offline' | 'settling' | 'calibrating' | 'calibrated' | 'needs_review'; reason: string;
                  connected_s: number | null; state_s: number | null; last_check_s: number | null;
                  last_success_s: number | null; boxes_moved: number | null } | null
}
/** Where a record came from (thesis traceability); set once, never rewritten. */
export type Provenance = 'REAL_OPERATION' | 'PHYSICAL_TEST' | 'BENCH_TEST' | 'SOFTWARE_TEST'
  | 'RECOVERED_HISTORY' | 'DEMO_DATA' | 'UNKNOWN_PROVENANCE'
export interface ExperimentTrial {
  id: number; repeat_number: number; input: string; expected: string; actual: string
  measurement: number | null; unit: string | null; result: 'PASS' | 'FAIL' | 'NA' | null; notes: string
  recorded_at: string
}
export interface Experiment {
  id: number; code: string; name: string; subsystem: string; operator_id: number | null
  device_id: number | null; firmware_version: string | null; hardware_configuration: string
  environment: string; network_state: string; data_mode: Provenance; test_condition: string
  expected_result: string; actual_result: string; result: 'PASS' | 'FAIL' | 'PARTIAL' | 'INCONCLUSIVE' | null
  notes: string; status: 'PLANNED' | 'RUNNING' | 'FINISHED'; started_at: string | null; ended_at: string | null
  created_at: string
  trials?: ExperimentTrial[]; records?: Record<string, number>
}
/** The camera service's recorder (GET /security/cameras/{id}/recording). */
export interface RecordingStatus {
  recording: boolean; file: string | null; started_at: string | null; started_by: string | null
  elapsed_s: number | null; parts: number; segment_s: number; ffmpeg: boolean; free_gb: number; min_free_gb: number
}
export interface Recording {
  file: string; size_bytes: number; recording: boolean; started_at: string | null; stopped_at: string | null
  duration_s: number | null; started_by: string | null; stopped_by: string | null; stop_reason: string | null
  /** Part n of N of one recording (split into 1-hour files). */
  part?: number | null; parts?: number | null; recording_started_at?: string | null
}
export interface EquipmentSuggestion {
  kind: string; score: number; name: string; x: number; y: number; w: number; h: number
  replaces: number | null          // a saved box that is off this item: "move it here"
}
/** A robot (read-only monitoring). Staff get the joint fields; students only the summary. */
export type RobotState = 'MOVING' | 'STATIONARY' | 'TELEMETRY_STALE' | 'OFFLINE' | 'UNKNOWN'
export type HomeState = 'HOME' | 'NEAR_HOME' | 'NOT_HOME' | 'UNKNOWN'
export interface Robot {
  device_id: number; device_uid: string; name: string; lab_id: number; model: string | null
  source: string | null; state: RobotState; home: HomeState; last_seen_at: string | null
  /** Telemetry comes from the simulator: shown as DEMO DATA, never as the real robot. */
  demo: boolean
  q?: number[] | null; qd?: number[] | null; tcp?: number[] | null; joints_moving?: boolean[] | null
  telemetry_age_ms?: number | null; telemetry_age_s?: number | null; rate_hz?: number | null
  extra?: Record<string, string | number | boolean | null> | null
  deviation_deg?: number[] | null; worst_joint?: string | null; worst_deg?: number | null
  calibration_version?: number | null; transport_ms?: number | null
  /** Telemetry vs camera (backend/app/services/robot_fusion.py). */
  fusion?: string | null; camera_view?: string | null
  fusion_evidence?: { source: string; value: string; detail: string }[] | null
}
export interface RobotEventRow {
  id: number; kind: string; joint: number | null; detail: Record<string, unknown> | null; source: string
  occurred_at: string; received_at: string; severity: 'INFO' | 'NOTICE' | 'WARNING' | 'CRITICAL'
  /** A completed movement whose recorded path can be replayed in 3D. */
  has_trajectory?: boolean
  booking_id: number | null; provenance: string
  context: { booking: { id: number; holder: string | null } | null; inside_per_door: string[]
             camera?: 'online' | 'offline' | 'none'
             camera_robot_box: { name: string; status: string } | null
             camera_named: { label: string; name: string; state: string; confidence: number }[] } | null
}
export interface RobotDetail extends Robot {
  home_calibration: { version: number; home_q: number[]; home_tcp: number[] | null; tolerance_deg: number
                      created_at: string; note: string } | null
  last_24h: Record<string, number>
  events: RobotEventRow[]
}
export interface ServiceHealth {
  key: string; name: string; group?: string; device_id?: number
  state: 'ONLINE' | 'DEGRADED' | 'OFFLINE' | 'STALE' | 'UNKNOWN' | 'SIMULATION'
  latency_ms: number | null; detail: string
  device_uid?: string; last_seen?: string | null; last_ok?: string | null; last_check?: string | null
  failing_since?: string | null; consecutive_failures?: number; guidance?: string | null; open_alerts?: number
}
// --- measurements (/api/metrics, read only, staff) ---
export type MetricQuality = 'VALID' | 'STALE' | 'DEVICE_OFFLINE' | 'OUT_OF_RANGE' | 'UNREGISTERED'
export interface MetricDef {
  name: string; label: string; unit: string; min: number; max: number; interval_s: number; calibration: string
  kind: 'gauge' | 'state'; group: string; status: 'IMPLEMENTED' | 'PLANNED'; source: string; note: string
}
export interface MetricLatest {
  device_id: number; device_uid: string; device_name: string; sensor_id: string; metric_name: string; label: string
  unit: string; group: string; kind: string; value: number; timestamp: string; freshness: number; quality: MetricQuality
  source: string; calibration_status: string; sampling_interval: number | null
  metadata: { provenance: string | null; simulated: boolean }
}
export interface MetricStats { n: number; avg: number | null; min: number | null; max: number | null; rejected: number }
export interface MetricHistory {
  metric: MetricDef; device_id: number; period: string; bucket_s: number; from: string; to: string
  series: { t: string; avg: number | null; min: number | null; max: number | null; n: number; rejected: number }[]
  stats: MetricStats; previous: MetricStats; coverage_pct: number; gaps: { from: string; to: string }[]; gap_count: number
  change_per_hour: number | null; generated_at: string
}
export interface MetricCoverage {
  device_id: number; device_uid: string; device_name: string; hours_with_data: number; window_hours: number
  coverage_pct: number; readings: number; last: string
}
export interface Diagnosis {
  device_id: number; device_uid: string; name: string; state: string; what_happened: string; statement: string
  evidence: string[]; causes: { cause: string; confidence: 'high' | 'medium' | 'low'; evidence: string[] }[]
  missing_evidence: string[]; checks: string[]; human_action: boolean; generated_at: string
  similar_incidents: { title: string; at: string; resolved: boolean; occurrences: number }[]
}
export interface MetricTimeline {
  items: { kind: string; id: number; at: string; text: string; level: string; device_uid: string | null }[]
  truncated: boolean; unavailable: string[]; privacy: string
}
export interface IdentityEvidence {
  people: { track_id: number; label: string | null; name: string | null
            explain: { state: string; confidence: number; source: string | null; conflict_with: string | null
                       evidence: { t: number; kind: string; detail: string; score: number | null }[] } | null }[]
  decisions: { t: number; kind: string; track_id: number; label: string | null; detail: string }[]
}

export interface SecurityZone {
  id: number; name: string; kind: 'EQUIPMENT' | 'DOOR'; asset_id: number | null; asset_tag: string | null
  x: number; y: number; w: number; h: number; alert_on_motion: boolean; ref_version: number
}
export type SecurityZoneIn = Omit<SecurityZone, 'id' | 'asset_tag' | 'ref_version'>
export interface SecurityEvent {
  id: number; device_id: number; lab_code: string | null; kind: string; title: string
  zone_name: string | null; detail: string; people_seen: number; people_inside: number
  has_snapshot: boolean; created_at: string; acknowledged_at: string | null; acknowledged_by: string | null
}

/** A request the door controller fetches and carries out (fingerprint enrollment). */
export interface DeviceCommand {
  id: number; command: string
  status: 'PENDING' | 'SENT' | 'RUNNING' | 'DONE' | 'FAILED' | 'EXPIRED' | 'CANCELLED'
  step: string | null; message: string | null; args: Record<string, unknown>
  created_at: string; expires_at: string; sent_at: string | null; completed_at: string | null
}

/** A consumable weighing bin (Robotics Lab, System 3). */
/** Guided bin calibration (2026-11-20): portal + the node's LCD show the same step and countdown. */
export interface BinCalibration {
  active: boolean
  step: 'CLEAR' | 'ZEROING' | 'CONTAINER' | 'PIECES' | 'DONE' | null
  step_no?: number
  steps?: number
  item_name?: string
  last_g?: number | null
  reading_fresh?: boolean
  held_s?: number
  hold_s?: number
  countdown_s?: number
  m0_g?: number | null
  parts_g?: number | null
  net_g?: number | null
  parts_ready?: boolean
  lcd?: [string, string]
  result?: { tare_g: number; unit_mass_g: number; pieces: number; net_g: number; item_name: string } | null
}

/** One scale, several items (2026-11-20): a saved calibration per kind of part. */
export interface BinItemProfile {
  id: number
  item_name: string
  category: string
  unit_mass_g: number | null
  tare_g: number | null
  calibrated_at: string | null
  is_selected: boolean
}

export interface InventoryBin {
  id: number; code: string; item_name: string; category: string
  lab_id: number; lab_code: string | null; device_uid: string | null
  mass_g: number | null; measured_at: string | null
  qty_live?: number | null; settled?: boolean   // 2026-11-17: live count while the weight moves
  odd_weight?: 'CONTAINER_OFF' | 'TOO_LIGHT' | null; live_mass_g?: number | null   // 2026-12-30: why there is no count
  still?: number | null   // 2026-12-30: the count one tap brings back after a change nobody made
  quality: 'VALID' | 'STALE' | 'MISSING' | 'DEVICE_OFFLINE'
  calibrated: boolean; tare_g: number | null; unit_mass_g: number | null
  noise_g: number | null; calibrated_at: string | null; min_change_g: number
  qty_est: number | null; qty_err: number | null; reorder_qty: number | null
  low: boolean; notes: string; is_active: boolean
  /** saved items this scale can count (one scale, several items) */
  items?: BinItemProfile[]
}
export interface InventoryTx {
  id: number; kind: 'WITHDRAWAL' | 'REFILL' | 'COUNT'
  delta_mass_g: number | null; delta_qty_est: number | null; qty_est_after: number | null
  actual_count: number | null; attribution: string; user_name: string | null
  booking_id: number | null; note: string; recorded_at: string
}

/** A tagged item of a lab's reusable smart bin (System 4). */
export interface BinItem {
  id: number; asset_tag: string; name: string; category: string
  status: 'AVAILABLE' | 'CHECKED_OUT' | 'MAINTENANCE' | 'RETIRED'
  holder: string | null; checked_out_at: string | null; nfc_uid?: string
}

/** Face photos a person sent for review (Profile -> Face ID). */
export interface FaceSubmission {
  id: number; user_id: number; user_name: string | null; auth_subject: string | null
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'RETAKE' | 'WITHDRAWN'
  photo_count: number; has_photos: boolean; created_at: string; reviewed_at: string | null
  reason: string | null; samples_saved: number | null; min_samples: number
  /** the person's own view: refused, so they must come to the lab staff */
  refused_until_seen?: boolean
  /** on submit: false when the face server could not check the photos */
  auto_checked?: boolean
}

/** Face enrollment status (Users & roles -> Edit user -> Face ID). */
/** Automatic capture on the face server: samples taken from the door camera's own stream. */
export interface RobotCheck { key: string; name: string; ok: boolean; detail: string }
/** Portal control of one robot. Motion stays UNAVAILABLE until the controller is commissioned. */
export interface RobotControl {
  device_id: number; model: string | null; adapter: string; controller_mode: string
  capabilities: { home: boolean; routines: string[]; stop: boolean; interface: string; unavailable_reason: string | null; home_program?: string }
  telemetry_age_s: number | null
  owner: { user_id: number; name: string; expires_in_s: number } | null
  control_mode?: string
  /** A simulator record: shown, but never counted as physical evidence. */
  simulated?: boolean
  /** Pre-conditions for a supervised physical test, from what the controller reports (both robots). */
  readiness?: { readiness: 'READY' | 'READY_FOR_PHYSICAL_TEST' | 'BLOCKED'; checks: RobotCheck[]; dependencies: string[] } | null
  /** UR5e master controls: phase is computed from joint FEEDBACK, never from a command reply. */
  master?: {
    phase: 'READY' | 'HOMING' | 'HOME_REACHED' | 'BLOCKED' | 'FAILED' | 'STOP_REQUESTED' | 'STOPPED'; detail: string
    readiness?: 'READY' | 'READY_FOR_PHYSICAL_TEST' | 'BLOCKED'; home_method?: string; home_program?: string
    checks?: RobotCheck[]
    home_q_deg: number[]; tolerance_deg: number; max_error_deg: number | null
    stop_latched: boolean; stop: { by: string; at: number; result?: string; restored?: boolean } | null; estop_note: string
    /** 'local_agent' = Home / Stop with the robot in LOCAL mode through the pendant-started portal program. */
    path?: 'local_agent' | 'dashboard'
    local?: {
      controller: { control_mode: 'LOCAL' | 'REMOTE' | 'UNKNOWN'; driver: 'PORTAL_PROGRAM' | 'OTHER_PROGRAM' | 'PENDANT_MANUAL' | 'IDLE'; moving?: boolean } | null
      agent_mode: string | null; program: string | null
      state: { robot_mode?: string; safety?: string; program_state?: string; polyscope?: string } | null
      home_checks: RobotCheck[] | null
    } | null
    local_limits?: string | null
    /** Automatic Home after the arm sat idle (agent UR_AUTO_HOME, off by default) - countdown, cancellable. */
    auto_home?: { enabled: boolean; phase: 'OFF' | 'WAITING' | 'COUNTDOWN' | 'SENT' | 'CANCELLED'; reason: string
      idle_s: number; countdown_s: number; idle_for_s: number | null; remaining_s: number | null
      last: { t: number; status: string; reason: string } | null; last_cancel: { t: number; reason: string } | null } | null
    /** Hardware stop relay on the controller's safeguard stop input (ESP32), null = not configured. */
    relay?: { configured: boolean; uid: string | null; online: boolean; last_poll_s: number | null; wanted: 'RUN' | 'STOP'
      relay: 'RUN' | 'STOP' | null; in_sync: boolean; latency_ms: number | null; fw: string | null; rssi: number | null } | null
  } | null
}
/** Admin screen shared with the students' PCs (in memory on the server, nothing recorded). */
export interface BroadcastState {
  active: boolean; by: string | null; by_id: number | null; source: 'browser' | 'master_pc' | null
  since: number | null; title: string; has_frame?: boolean; targets?: number[] | null
}
/** Upload one captured frame of the admin's screen (raw JPEG). */
/** "Scan the lab": one asset identified by its QR marker, with the authoritative live state of that record. */
export interface ScanFact { label: string; value: string | number; quality: 'LIVE' | 'STALE' | 'RECORD' | string }
export interface ScanCard {
  code: string; kind: 'device' | 'bin' | 'asset'; key: string; name: string; type: string; lab_code: string | null
  status: string; last_seen_at: string | null; seconds_since_seen: number | null
  facts: ScanFact[]
  readings: { metric: string; value: number; unit: string; at: string; age_s: number; quality: 'LIVE' | 'STALE' }[]
  open_alerts: number; open_issues_in_lab: number; link: string; ask: string
  /** Structured live data of the resolved asset (backend services/live_target.py) - never estimated from the image. */
  live?: LiveBlock | null
  guide?: ScanGuide | null
}
export interface LiveJoint { index: number; name: string; deg: number; vel_deg_s: number | null }
export interface LiveBin { code: string; item: string; mass_g: number | null; qty_est: number | null; qty_err: number | null

  calibrated: boolean; quality: string; reorder_qty: number | null; low: boolean; stock_max: number | null
  measured_at: string | null; age_s: number | null; count_is: string }
export type LiveBlock =
  | { type: 'robot'; connection: 'LIVE' | 'STALE' | 'OFFLINE' | 'NO_TELEMETRY'; telemetry_age_s: number | null
      received_at: string | null; model: string | null; state: string | null; control: string | null; home: string | null
      robot_mode: string | number | null; safety_mode: string | number | null; program_state: string | null
      joints: LiveJoint[]; tcp: { x_mm: number; y_mm: number; z_mm: number; rx: number; ry: number; rz: number; rotation: string } | null
      rate_hz: number | null; simulation: boolean; note: string | null }
  | { type: 'consumables'; online?: boolean; bins: LiveBin[] }
  | { type: 'reusable_bin'; online: boolean; source: string
      items: { tag: string; name: string; status: string; holder: string | null; nfc_tagged: boolean; since: string | null }[] }
  | { type: 'environment'; online: boolean; readings: ScanCard['readings']
      open_alerts: { title: string; severity: string; at: string | null }[] }
  | { type: 'door'; online: boolean; age_s: number | null; door: 'OPEN' | 'CLOSED' | null }
  | { type: 'pc'; online: boolean; age_s: number | null; agent_state: string | null; mode: string; os_user?: string | null }
  | { type: 'device'; online: boolean; age_s: number | null }
export interface ScanAnswer extends Omit<AnswerParts, 'sources'> {
  answer: string; deterministic: boolean; ms: number; model?: string; instant?: boolean
  target: { code?: string; name?: string; person?: string } | null
  /** title (the assistant) or label (the face match card) */
  sources?: { title?: string; kind?: string; date?: string | null; label?: string }[]; live?: LiveBlock | null
}
/** What a thing is, does and how to use it: the device guide, never a live value. `place` only for a scanned marker. */
export interface ScanGuide {
  class: string | null; name: string; what: string; does: string | null; use: string | null; safety: string | null; place: string | null
}
export interface AppearanceHint { decision: 'PROBABLE' | 'AMBIGUOUS' | 'UNKNOWN'; note: string
  best: { code: string; class: string; inliers: number; box?: { x: number; y: number; w: number; h: number }; box_kind?: string; confidence?: number; label?: string | null; registered?: boolean } | null; candidates: { code: string; inliers: number }[]
  /** 2026-11-02: every object the detectors saw in this frame (several at once), most confident first */
  detections?: { code: string; class: string; label: string | null; confidence: number; box: { x: number; y: number; w: number; h: number }; registered: boolean }[] }
/** The assistant's answer as it is written (2026-11-11). onText gets the whole text so far each time it grows;
 *  the promise resolves with the complete answer (same shape as the non-streamed call). An instant answer
 *  arrives as one piece. Throws ApiError like any other call. */
export async function aiAskStream(student: boolean, question: string,
                                  history: { role: 'user' | 'assistant'; content: string }[],
                                  onText: (soFar: string) => void, signal?: AbortSignal,
                                  source: 'lab' | 'project' = 'lab',
                                  onWait?: (busy: string | null) => void): Promise<AiAnswer> {
  const token = getToken()
  const res = await fetch(`/api/ai/${student ? 'student/' : ''}ask/stream`, {
    method: 'POST', cache: 'no-store', signal,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: JSON.stringify({ question, history: history.slice(-8), source }) })
  if (res.status === 401 && token) expired()
  if (!res.ok || !res.body) throw await parseError(res)
  const reader = res.body.getReader()
  const dec = new TextDecoder()
  let buf = '', st = freshStream<AiAnswer>()
  const take = (line: string) => {
    const before = st.text
    st = foldLine(st, line)
    if (st.error) throw new ApiError(503, st.error)
    if (st.text !== before) onText(st.text)
    else if (st.writing && !st.text && !st.final) onWait?.(st.busy ?? null)
  }
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buf += dec.decode(value, { stream: true })
    let nl: number
    while ((nl = buf.indexOf('\n')) >= 0) { take(buf.slice(0, nl)); buf = buf.slice(nl + 1) }
  }
  take(buf)
  if (!st.final) throw new ApiError(503, 'The answer stopped before it was complete - please ask again.')
  return st.final
}

/** Which enclosure a frame LOOKS like - a hint only; identity and live data still need the asset's QR marker. */
export async function scanAppearance(jpeg: Blob): Promise<AppearanceHint> {
  const token = getToken()
  const r = await fetch('/api/scan/appearance', { method: 'POST', body: jpeg, cache: 'no-store',
    headers: { 'Content-Type': 'image/jpeg', ...(token ? { Authorization: `Bearer ${token}` } : {}) } })
  if (!r.ok) throw new Error(`Box match failed (${r.status})`)
  return r.json()
}
/** One target-aware question from the live camera: the server resolves the target from the marker / face ticket. */
export async function scanAsk(question: string, target: { code?: string | null; ticket?: string | null; seen?: { class: string; confidence: number }[] },
                              history: { role: 'user' | 'assistant'; content: string }[], signal?: AbortSignal): Promise<ScanAnswer> {
  const token = getToken()
  const r = await fetch('/api/scan/ask', {
    method: 'POST', signal, cache: 'no-store',
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: JSON.stringify({ question, code: target.code ?? null, ticket: target.ticket ?? null, seen: target.seen ?? [], history: history.slice(-6) }),
  })
  if (!r.ok) {
    const d = await r.json().catch(() => ({ detail: '' }))
    throw new Error(r.status === 409 ? 'The face match expired - point the camera at the face again'
      : r.status === 404 ? 'That marker is not a Smart Lab asset' : d.detail || `Question failed (${r.status})`)
  }
  return r.json()
}
export interface ScanRegistryItem { code: string; kind: string; key: string; name: string; type: string; lab_code: string | null }
export interface ScanPeople {
  w: number; h: number; ms: number; proxy_ms: number; engine: string; class: 'person'
  boxes: { x: number; y: number; w: number; h: number; score: number }[]
  /** Extra wait before the next picture: the fixed cameras have priority on the graphics card. */
  wait_ms?: number
  /** Lab equipment in the same pass (monitor / laptop / keyboard) - a generic class, never which device. */
  objects?: { x: number; y: number; w: number; h: number; score: number; label: string }[]
}
/** One phone frame -> person boxes (generic class, never a name). 429 = the detector is busy: skip this frame. */
export async function scanPeople(jpeg: Blob, signal: AbortSignal): Promise<ScanPeople | null> {
  const token = getToken()
  const r = await fetch('/api/scan/people', {
    method: 'POST', body: jpeg, signal, cache: 'no-store',
    headers: { 'Content-Type': 'image/jpeg', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  })
  if (r.status === 429) return null
  if (!r.ok) throw new Error(r.status === 503 ? 'People boxes are off: the camera program is not running.'
                                              : `People detection failed (${r.status})`)
  return r.json()
}
/** The printable marker image (needs the sign-in, so it is fetched, not linked). */
export async function scanMarkerBlob(code: string): Promise<Blob> {
  const token = getToken()
  const r = await fetch(`/api/scan/marker.png?code=${encodeURIComponent(code)}`,
                        { headers: token ? { Authorization: `Bearer ${token}` } : {} })
  if (!r.ok) throw new Error(`Marker ${code}: ${r.status}`)
  return r.blob()
}

/** The vector QR of a marker (responsive preview) and its category (X-Marker-Category / X-Marker-Source). */
export async function scanMarkerSvg(code: string): Promise<{ blob: Blob; category: string; source: string }> {
  const token = getToken()
  const r = await fetch(`/api/scan/marker.svg?code=${encodeURIComponent(code)}`,
                        { headers: token ? { Authorization: `Bearer ${token}` } : {} })
  if (!r.ok) throw new Error(`Marker ${code}: ${r.status}`)
  return { blob: await r.blob(), category: r.headers.get('X-Marker-Category') ?? 'equipment', source: r.headers.get('X-Marker-Source') ?? '' }
}
/** All markers of one kind as an A4 PDF (prints from a phone, where window.print() of the page does nothing). */
export async function scanMarkersPdf(kind: string, style: "art" | "pack" = "art"): Promise<Blob> {
  const token = getToken()
  const r = await fetch(`/api/scan/markers.pdf?kind=${encodeURIComponent(kind)}&style=${style}`,
                        { headers: token ? { Authorization: `Bearer ${token}` } : {}, cache: 'no-store' })
  if (!r.ok) throw new Error(r.status === 404 ? 'No assets of this kind to print' : `Print sheet failed (${r.status})`)
  return r.blob()
}

export interface ScanPerson { name: string; auth_subject: string; role: string; department: string | null;
  student_id: string | null; inside_by_door: boolean; score?: number | null; verified_at?: string | null }
export interface ScanIdentify { face: boolean; known: boolean; score: number | null; second: number | null; ms: number;
  person?: ScanPerson; ticket?: string; reason?: string }

/** One phone frame -> the enrolled person on a CLEAR face match (null = the face server is busy, skip this frame). */
export async function scanIdentify(jpeg: Blob, signal: AbortSignal): Promise<ScanIdentify | null> {
  const token = getToken()
  const r = await fetch('/api/scan/identify', {
    method: 'POST', body: jpeg, signal, cache: 'no-store',
    headers: { 'Content-Type': 'image/jpeg', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  })
  if (r.status === 429) return null
  if (!r.ok) throw new Error(r.status === 503 ? 'Names are off: the face program is not running.' : `Face check failed (${r.status})`)
  return r.json()
}

export async function uploadBroadcastFrame(jpeg: Blob): Promise<number> {
  const token = getToken()
  const r = await fetch('/api/equipment/broadcast/frame', {
    method: 'POST', body: jpeg,
    headers: { 'Content-Type': 'image/jpeg', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  })
  return r.status
}
/** A staff action on a lab PC; the status is what the PC agent itself reported. */
export interface PcAction {
  id: number; status: 'QUEUED' | 'EXECUTING' | 'COMPLETED' | 'FAILED' | 'EXPIRED' | string
  message: string | null; action: string; app?: string; created_at: string; completed_at: string | null
}
export interface RobotCommandResult { status: string; reason: string; command_id: string | null; action: string | null }

export interface FaceAuto {
  active: boolean; name?: string; saved?: number; target?: number; samples?: number
  frames?: number; hint?: string; seconds?: number; first_sample_s?: number | null; ended?: string | null
}

export interface FaceStatus {
  auth_subject: string | null; face_enrolled_at: string | null
  samples: number; has_photo: boolean; face_server_online: boolean
  camera_page_url: string; target_samples: number; min_samples: number
}

export interface AccessSetup {
  complete: boolean; needed: boolean; auth_subject: string | null
  items: AccessSetupItem[]; summary: string; pending: string[]
}

export interface Lab {
  id: number
  code: string
  name: string
  description: string
  location: string
  capacity: number
  /** Presentation grouping only — a lab is booked as a room, not a discipline. */
  category: string
  /** Whether access-control hardware is actually installed at this door. */
  has_controller: boolean
  exclusive_booking: boolean
  require_booking_for_rfid: boolean
  is_active: boolean
}

export interface BookingSlot {
  booking_id: number | null
  start_time: string
  end_time: string
  status: BookingStatus
  is_mine: boolean
  user_name: string | null
}

export interface LabOverview {
  lab: Lab
  occupied: boolean
  occupants: number
  available_now: boolean
  controller_online: boolean | null
  door_closed: boolean | null
  next_booking_at: string | null
  bookings_today: number
  open_issues: number
  high_priority_issues: number
}

export interface Device {
  id: number
  device_uid: string
  name: string
  device_type: 'MASTER_CONTROLLER' | 'CAMERA' | 'FACE_SERVER' | 'SENSOR_NODE' | 'SECURITY_CAMERA' | 'ROBOT' | 'PC' | 'OTHER'
  lab_id: number
  /** Uses its own key (Devices -> Issue key) rather than the shared one. */
  has_own_key?: boolean
  lab_code?: string | null
  ip_address: string | null
  firmware_version: string | null
  last_seen_at: string | null
  is_online: boolean
  door_closed: boolean | null
  component_state?: Record<string, unknown> | null
  /** ONLINE / OFFLINE / NO_DATA (never reported). */
  state: 'ONLINE' | 'DEGRADED' | 'OFFLINE' | 'NO_DATA'
  seconds_since_seen: number | null
  /** Why the state is what it is when another device or the portal reports it. */
  state_note?: string | null
}

export interface LabIssueBrief {
  id: number
  ticket_number: string | null
  title: string
  category: IssueCategory
  severity: IssueSeverity
  status: IssueStatus
  asset_name: string | null
  created_at: string
  is_mine: boolean
}

export interface LabStatus {
  lab: Lab
  occupied: boolean
  occupants: number
  current_booking_id: number | null
  current_users: string[]
  door_closed: boolean | null
  controller_online: boolean | null
  camera_online: boolean | null
  next_booking_at: string | null
  current_booking: BookingSlot | null
  upcoming: BookingSlot[]
  devices: Device[]
  open_issues: number
  high_priority_issues: number
  recent_issues: LabIssueBrief[]
}

export interface BookingEquipmentChoice {
  bin_asset_ids: number[]
  consumables: { inventory_bin_id: number; quantity: number }[]
  /** Each "PC" or "ASSET:<id>"; several allowed (robot + PC); empty = none. */
  workstations: string[]
}
export interface BookingItem {
  kind: 'BIN_ITEM' | 'CONSUMABLE' | 'WORKSTATION'
  asset_id?: number | null
  inventory_bin_id?: number | null
  quantity?: number | null
  label: string
}
export interface EquipmentOptions {
  bin_items: { id: number; name: string; asset_tag: string; state: string }[]
  consumables: { id: number; name: string; category: string }[]
  workstations: { key: string; name: string; state: string }[]
}

export interface Booking {
  id: number
  /** Equipment chosen while booking. */
  equipment?: BookingItem[]
  user_id: number
  lab_id: number
  start_time: string
  end_time: string
  reason: string
  status: BookingStatus
  created_at: string
  cancelled_at?: string | null

  /** When the person ACTUALLY entered, as opposed to when they booked. */
  first_entry_at?: string | null
  last_entry_at?: string | null
  entry_count: number
  /** Minutes late (positive) or early (negative); null if never used. */
  entry_delay_minutes?: number | null
  currently_inside: boolean
  /** Only when an exit was actually observed. */
  last_exit_at?: string | null
  time_inside_minutes?: number | null
  qr_active: boolean

  lab_name?: string | null
  lab_code?: string | null
  lab_category?: string | null
  user_name?: string | null
  user_email?: string | null
}

export interface Session {
  id: number
  lab_id: number
  user_id: number
  booking_id: number | null
  entry_method: AuthMethod
  second_factor: AuthMethod | null
  started_at: string
  door_opened_at: string | null
  door_closed_at: string | null
  ended_at: string | null
  end_reason: SessionEndReason | null
  user_name?: string | null
  lab_code?: string | null
  duration_minutes: number | null
}

export interface QrPayload {
  booking_id: number
  token: string
  qr_png_base64: string
  valid_from: string
  valid_until: string
  status: BookingStatus
  lab_code: string
  lab_name: string
  is_currently_valid: boolean
}

export interface AccessEvent {
  id: number
  event_type: string
  lab_id: number | null
  user_id: number | null
  booking_id: number | null
  device_id: number | null
  method: string | null
  result: string | null
  reason: string | null
  message: string
  created_at: string
  user_name?: string | null
  lab_code?: string | null
  device_name?: string | null
}

export interface TraceSummary {
  first_factor: AuthMethod | null
  first_factor_identity: string | null
  qr_result: string | null
  second_factor: AuthMethod | null
  second_factor_identity: string | null
  result: 'GRANTED' | 'DENIED' | null
  denial_reason: string | null
  entry_at: string | null
  door_opened_at: string | null
  door_closed_at: string | null
  exit_at: string | null
  exit_recorded: boolean
  session_end_reason: SessionEndReason | null
  duration_minutes: number | null
  attempts: number
  denials: number
}

export interface BookingTrace {
  booking: Booking
  user: { id: number; full_name: string; role: Role; auth_subject: string | null }
  lab: Lab
  token: {
    issued_at: string; valid_from: string; valid_until: string
    revoked_at: string | null; last_used_at: string | null
    use_count: number; state: 'ISSUED' | 'VALID' | 'EXPIRED' | 'REVOKED'
  } | null
  summary: TraceSummary
  sessions: Session[]
  events: AccessEvent[]
}

export interface SessionTrace {
  session: Session
  user: { id: number; full_name: string; role: Role; auth_subject: string | null }
  lab: Lab
  booking: Booking | null
  summary: TraceSummary
  events: AccessEvent[]
}

export interface Asset {
  id: number
  asset_tag: string
  name: string
  category: string
  lab_id: number
  status: 'AVAILABLE' | 'CHECKED_OUT' | 'MAINTENANCE' | 'RETIRED'
  notes: string
  lab_code?: string | null
  lab_name?: string | null
  lab_location?: string | null
  open_issues: number
  serial_number?: string | null
  holder_id?: number | null
  /** Staff only. */
  holder_name?: string | null
  checked_out_at?: string | null
  last_inspected_at?: string | null
  next_maintenance_at?: string | null
  maintenance_due: boolean
  /** NFC sticker for the reusable smart bin; null = not tagged. */
  nfc_uid?: string | null
  unit_mass_g?: number | null
  /** Kept in the reusable smart bin (System 4), not fixed equipment. */
  bin_item?: boolean
}

export interface LifecycleEntry {
  at: string
  kind: 'ISSUE_REPORTED' | 'ISSUE_RESOLVED' | 'INSPECTION' | 'CHECKOUT' | 'RETURN' | 'STATUS'
  title: string
  detail: string
  actor: string | null
  issue_id: number | null
}

export interface AssetDetail {
  asset: Asset
  lab: Lab
  transactions: { id: number; action: string; note: string; created_at: string;
                  user_name: string | null }[]
  maintenance: {
    id: number; ticket_number: string | null; title: string
    category: IssueCategory; severity: IssueSeverity; status: IssueStatus
    created_at: string; resolved_at: string | null; technician: string | null
    resolution_notes: string; is_mine: boolean
  }[]
  lifecycle: LifecycleEntry[]
}

export interface Alert {
  id: number
  lab_id: number | null
  device_id: number | null
  severity: 'INFO' | 'WARNING' | 'CRITICAL'
  title: string
  detail: string
  is_resolved: boolean
  created_at: string
  resolved_at: string | null
  lab_code?: string | null
}

export interface Summary {
  total_labs: number
  occupied_labs: number
  active_bookings: number
  upcoming_bookings: number
  granted_today: number
  denied_today: number
  devices_online: number
  devices_total: number
  open_alerts: number
  labs_with_hardware: number
  active_users: number
  bookings_today: number
  pending_bookings: number
  people_inside: number
  security_events_today: number
  assets_total: number
  assets_in_maintenance: number
  assets_checked_out: number
  open_issues: number
  critical_issues: number
  high_issues: number
  unassigned_issues: number
  overdue_issues: number
}

export interface IssuePhoto {
  id: number
  stage: PhotoStage
  original_filename: string
  content_type: string
  size_bytes: number
  width: number
  height: number
  created_at: string
  uploaded_by_name: string | null
}

export interface IssueComment {
  id: number
  body: string
  is_internal: boolean
  created_at: string
  author_id: number
  author_name: string | null
  author_role: Role | null
}

export interface IssueHistory {
  id: number
  event_type: string
  old_status: IssueStatus | null
  new_status: IssueStatus | null
  message: string
  created_at: string
  actor_name: string | null
  actor_role: Role | null
}

export interface Issue {
  id: number
  ticket_number: string | null
  lab_id: number
  asset_id: number | null
  device_id: number | null
  access_event_id: number | null
  category: IssueCategory
  severity: IssueSeverity
  status: IssueStatus
  title: string
  description: string
  additional_comments: string
  resolution_notes: string
  reporter_id: number
  assigned_to_id: number | null
  created_at: string
  updated_at: string
  acknowledged_at: string | null
  resolved_at: string | null
  closed_at: string | null
  lab_code: string | null
  lab_name: string | null
  asset_tag: string | null
  asset_name: string | null
  device_name: string | null
  reporter_name: string | null
  assignee_name: string | null
  photo_count: number
  is_overdue: boolean
}

export interface IssueDetail extends Issue {
  photos: IssuePhoto[]
  comments: IssueComment[]
  history: IssueHistory[]
  can_manage: boolean
  can_close: boolean
  can_comment: boolean
  can_add_photos: boolean
  allowed_statuses: IssueStatus[]
}

export interface CountRow { key: string; label: string; count: number }

export interface IssueSummary {
  open: number
  critical: number
  high: number
  in_progress: number
  waiting_for_parts: number
  unassigned: number
  overdue: number
  resolved_this_month: number
  total: number
  avg_resolution_hours: number | null
  by_lab: CountRow[]
  by_category: CountRow[]
  by_asset: CountRow[]
  by_status: CountRow[]
  trend: { day: string; created: number; resolved: number }[]
  sla_hours: Record<IssueSeverity, number>
}

export interface Notification {
  id: number
  kind: string
  severity: 'info' | 'warning' | 'critical'
  title: string
  body: string
  link: string | null
  issue_id: number | null
  booking_id: number | null
  is_read: boolean
  created_at: string
  /** "n8n" (automation) or "portal"; null = from before this was recorded. */
  source?: string | null
}
export type InboxTab = 'all' | 'unread' | 'n8n' | 'portal' | 'critical'
export interface Inbox {
  items: Notification[]; total: number; counts: Record<InboxTab, number>; kinds: string[]
}

export interface SystemStatus {
  status: 'HEALTHY' | 'DEGRADED'
  /** Optional uplink; null = not checked yet. Not part of 'healthy'. */
  internet?: boolean | null
  api: boolean
  database: boolean
  websocket_clients: number
  devices_online: number
  devices_total: number
  devices_reporting: number
  controllers_online: number
  controllers_total: number
  offline_devices?: string[]
  last_heartbeat_at: string | null
  time: string
}

export interface SystemConfig {
  environment: string
  booking_auto_approve: boolean
  max_booking_hours: number
  booking_grace_minutes: number
  booking_reminder_minutes: number
  qr_token_bytes: number
  access_token_expire_minutes: number
  device_stale_seconds: number
  max_upload_mb: number
  max_photos_per_issue: number
  image_max_dimension: number
  issue_sla_hours: Record<string, number>
  storage_backend: string
}

export interface ReportsOverview {
  period_days: number
  generated_at: string
  bookings_by_lab: { label: string; name: string; count: number; hours: number; used: number }[]
  booking_volume: { day: string; count: number }[]
  booking_hours_utc: { hour: number; count: number }[]
  entry_hours_utc: { hour: number; count: number }[]
  utilisation: { bookings: number; finished: number; used: number; no_show: number;
                 used_rate: number | null }
  entry_delays: Partial<Record<'early' | 'on_time' | 'late_5_15' | 'late_15_30' | 'late_30_plus', number>>
  access_outcomes: { day: string; granted: number; denied: number }[]
  denial_reasons: { reason: string; count: number }[]
  asset_checkouts: { label: string; count: number }[]
}

// --- analytics (Operations Center, lab twin, my usage) ----------------------
export interface EnvSeries {
  metric: string; unit: string; min: number | null; max: number | null
  latest: number; latest_at: string
  /** Readings in the period (points is a sparkline of at most 120). */
  count?: number
  points: { t: string; v: number; lab_id: number }[]
}
/** Latest environment value per metric with its quality (System 2). */
export type EnvQuality = 'VALID' | 'STALE' | 'MISSING' | 'DEVICE_OFFLINE' | 'OUT_OF_RANGE'
/** A smoke / flame alarm still open (GET /labs/hazards/active). */
export interface ActiveHazard {
  alert_id: number; lab_id: number; lab_code: string; metric: string
  label: string; title: string; detail: string; at: string | null
}

export interface LabEnvironment {
  node: { device_uid: string; online: boolean | null; last_seen_at: string | null } | null
  metrics: Record<'temperature' | 'humidity' | 'smoke' | 'flame' | 'water_leak' | 'motion' | 'emergency',
                  { value: number | null; unit: string | null; at: string | null; quality: EnvQuality }>
  hazards: string[]
}

export interface EnvironmentBlock {
  hours: number; has_data: boolean; message: string | null; series: EnvSeries[]
}
export interface AutomationStatus {
  api_enabled: boolean; push_enabled: boolean; dispatcher_running: boolean
  push_types: string[]
  outbox: { PENDING: number; DELIVERED: number; FAILED: number; SKIPPED: number }
  last_delivered_at: string | null
  last_error: { event_type: string; error: string; at: string } | null
  recent_runs: { workflow: string; status: string; summary: string; at: string }[]
}
export interface OpsDevice {
  device_id: number; name: string; type: string; lab_code: string | null
  state: 'ONLINE' | 'DEGRADED' | 'OFFLINE' | 'NO_DATA'; last_seen_at: string | null
  components: Record<string, boolean> | null
  offline_events: number; offline_minutes: number | null
  outages: { from: string; to: string }[]
}
export interface Operations {
  period_days: number; lab_id: number | null; generated_at: string
  timezone: string; open_hours_per_day: number
  utilisation: { lab_id: number; lab_code: string; lab_name: string; booked_hours: number
                 available_hours: number; utilisation: number | null; bookings: number
                 used: number }[]
  booked_heatmap: number[][]
  entry_heatmap: number[][]
  funnel: { step: string; count: number }[]
  granted_by_method: { method: string; count: number }[]
  access_outcomes: { day: string; granted: number; denied: number }[]
  denial_reasons: { reason: string; count: number }[]
  security: { identity_mismatch: number; alarms: number }
  sessions: {
    started: number; open_now: number; end_reasons: Record<string, number>
    exit_recorded: number; median_minutes: number | null
    duration_buckets: { label: string; count: number }[]
    second_factor: { entry: string; second: string; count: number }[]
  }
  devices: OpsDevice[]
  maintenance: {
    open: number; overdue: number; unassigned: number
    by_severity: { severity: string; count: number }[]
    flow: { day: string; opened: number; resolved: number }[]
    median_hours_to_resolve: { severity: string; hours: number; resolved: number }[]
    sla_hours: Record<string, number>
  }
  automation: AutomationStatus
  environment: EnvironmentBlock
}
export interface LabTwin {
  lab_id: number; days: number; timezone: string; open_hours_per_day: number
  heatmap: number[][]; heatmap_unit: string
  days_strip: { day: string; booked_hours: number }[]
  has_bookings: boolean
  environment: EnvironmentBlock
}
export interface MyStats {
  period_days: number; booked_hours: number; sessions_finished: number
  attended: number; attendance_rate: number | null; upcoming: number
  cancelled: number; by_lab: { lab_code: string; count: number }[]
  weekly_hours: { week: string; hours: number }[]
}

export interface TrendWeek {
  week: string; partial: boolean; bookings: number; booked_hours: number
  finished: number; no_shows: number; late: number; entries: number
  granted: number; denied: number; no_show_rate: number | null; late_rate: number | null
}
export interface Trends {
  weeks: number; timezone: string; late_minutes: number; series: TrendWeek[]
  week_over_week: Record<string, { current: number; previous: number | null; change: number | null }>
  by_lab: { lab_code: string; finished: number; no_shows: number; late: number; attended: number
            no_show_rate: number | null; late_rate: number | null }[]
}
export interface Priority {
  issue_id: number; ticket: string; title: string; lab_code: string | null
  severity: string; category: string; status: string; assigned: boolean
  age_hours: number; sla_hours: number | null; overdue: boolean
  bookings_next_24h: number; score: number; reasons: string[]; link: string
}
/** A chart the agent answered with: data from the records; the chat draws it. */
export interface AiChartData {
  kind: 'bar' | 'pie'; title: string; x: string[]; stacked?: boolean
  /** Axis titles from the agent, when it gives them. */
  x_label?: string; y_label?: string
  series: { name: string; color: string; data: number[]; colors?: string[] }[]
}
export interface AiAnswer extends AnswerParts {
  answer: string; tools_used: string[]; model: string
  /** Answered by the agent straight from the records (no model). */
  instant?: boolean; link?: { label: string; to: string }; charts?: AiChartData[]
  /** Booking proposals (2026-10-27): shown with Confirm; nothing changes until the user confirms. */
  actions?: AiAction[]
}
export type AiAction =
  | { type: 'create_booking'; lab_id: number; start_time: string; end_time: string; reason: string; label: string }
  | { type: 'cancel_booking'; booking_id: number; label: string }
  | { type: 'ack_alert'; alert_id: number; label: string }
  | { type: 'create_issue'; lab_id: number; device_id: number | null; category: IssueCategory; severity: IssueSeverity
      title: string; description: string; label: string }
export interface ManagementReport {
  charts?: AiChartData[]
  kind: 'weekly' | 'monthly'; span: string; title: string; period_label: string; generated_at: string
  lines: string[]
  bookings: { total: number; confirmed: number; cancelled: number; rejected: number; finished: number
    attended: number; no_show: number; attendance_rate: number | null; booked_hours: number }
  access: { granted: number; denied: number; identity_mismatch: number; forced_entry: number; door_held_open: number }
  sessions: { started: number; exit_recorded: number; exit_not_recorded: number }
  maintenance: { opened: number; resolved: number; open_now: number; critical_open: number; overdue_now: number }
  devices: { offline_now: string[]; offline_events: number }
  alerts: { opened: number }
  labs: { lab_code: string; bookings: number; hours: number; attended: number }[]
  change_pct: { bookings: number | null; hours: number | null; entries: number | null }
  equipment: { device_uid: string; name: string; kind: string; lab_code: string | null; running_h: number
    idle_h: number; fault_h: number; faults: number; users: number; master_pc: boolean }[]
  insights: { kind: string; title: string; lab_code: string | null; count: number; severity: string
    recommendation: string; first?: string | null; last?: string | null
    cause?: string; steps?: string[]; done_when?: string; ongoing?: boolean; unresolved?: number }[]
  top_denials: { reason: string; count: number; meaning: string }[]
}
export interface AiStatus {
  configured: boolean; provider: 'ollama' | null; model: string | null
  student_model?: string | null; reachable: boolean; missing_models: string[]; questions_per_hour: number
}

// ---------------------------------------------------------------------------
/** PC mode staff set; LOCKED = access removed (the agent keeps the PC locked). */
export type PcMode = 'NORMAL' | 'EXAM' | 'MAINTENANCE' | 'LOCKED'

const TOKEN_KEY = 'slp.token'

// Owner's choice 2026-10-14: a page opened in a NEW TAB (e.g. the IoT dashboard) must be signed in
// at once, so the token lives in localStorage (shared by the browser's tabs). Sign out clears it
// for every tab; the token still expires on the server as before.
export function getToken(): string | null {
  try { return localStorage.getItem(TOKEN_KEY) ?? sessionStorage.getItem(TOKEN_KEY) } catch { return null }
}
export function setToken(t: string | null) {
  try {
    if (t) localStorage.setItem(TOKEN_KEY, t)
    else { localStorage.removeItem(TOKEN_KEY); lastOk.clear(); shared.clear() }      // signed out: nothing kept to show
    sessionStorage.removeItem(TOKEN_KEY)
  } catch { /* private mode - the in-memory session still works */ }
}

export class ApiError extends Error {
  status: number
  code?: string
  constructor(status: number, message: string, code?: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

function expired(): never {
  setToken(null)
  // Full reload so every component drops its stale state at once.
  if (!location.pathname.startsWith('/login')) {
    location.href = `/login?expired=1&next=${encodeURIComponent(location.pathname)}`
  }
  throw new ApiError(401, 'Session expired')
}

async function parseError(res: Response): Promise<ApiError> {
  let message = res.statusText || `Request failed (${res.status})`
  let code: string | undefined
  try {
    const body = await res.json()
    if (typeof body.detail === 'string') message = body.detail
    else if (body.detail?.message) {
      message = body.detail.message
      code = body.detail.code
    } else if (Array.isArray(body.detail) && body.detail[0]?.msg) {
      // FastAPI validation error: first human-readable message.
      message = String(body.detail[0].msg).replace(/^Value error, /, '')
      code = 'VALIDATION'
    }
  } catch { /* non-JSON error body */ }
  // The web server's own gateway errors (API restarting / unreachable) carry no detail: say what it means.
  // Writes are not repeated automatically (2026-10-20: "Request failed (502)" on Approve during a deploy).
  if (code === undefined && [502, 503, 504].includes(res.status) && /^(Bad Gateway|Service Unavailable|Gateway Time-?out|Request failed)/i.test(message))
    message = 'The portal server was restarting or unreachable, so this did not go through. Wait a few seconds and press it again.'
  return new ApiError(res.status, message, code)
}

// While the API restarts (about 12 s: migrations, seed, start-up) the web
// server answers 502/503/504. Reads wait and try again for up to ~25 s instead
// of leaving "Bad Gateway" on the page; writes are never repeated.
const RETRY_MS = [1000, 2000, 3000, 4000, 5000, 5000, 5000]
async function fetchRetrying(url: string, init: RequestInit): Promise<Response> {
  const read = !init.method || init.method === 'GET'
  for (let i = 0; ; i++) {
    try {
      const res = await fetch(url, init)
      if (!read || i >= RETRY_MS.length || ![502, 503, 504].includes(res.status)) return res
    } catch (e) {
      if (!read || i >= RETRY_MS.length) throw e
    }
    await new Promise(r => setTimeout(r, RETRY_MS[i]))
  }
}

// Identical GETs share one request: widgets that mount together (dashboard cards, the header,
// polling panels) used to fetch /summary or /system/status two or three times at once, which
// queued behind the browser's 6-connection limit. In flight + 1 s window; writes never shared.
// Every write clears the shared reads, when it starts and when it ends (2026-10-20: a photo uploaded within
// 1 s of opening an issue stayed invisible - the reload got the pre-upload answer; e2e/workflows.mjs).
const SHARE_MS = 1000
const shared = new Map<string, { at: number; p: Promise<unknown>; ttl?: number }>()
/** A private copy of a shared response. structuredClone is missing in Chrome < 98 (lab PCs on Windows 7
 *  run old Chrome - sign-in failed there, 2026-10-21); API responses are plain JSON, so a JSON copy is exact. */
function cloneData<T>(v: T): T {
  if (v === undefined || v === null || typeof v !== 'object') return v
  return typeof structuredClone === 'function' ? structuredClone(v) : JSON.parse(JSON.stringify(v)) as T
}

// A tab in the background (another tab in front, window minimised) re-uses the last answer of each poll for up
// to HIDDEN_REUSE_MS instead of asking the server again (2026-10-26: 61 page timers kept polling hidden tabs).
// Alarms, the emergency state and screen sharing always go to the server.
const HIDDEN_REUSE_MS = 60_000                  // back in front: at most one poll interval + 60 s old
const ALWAYS_LIVE = /^\/(labs\/hazards|emergency|share|broadcast|auth|notifications\/unread)/
const lastOk = new Map<string, { at: number; v: unknown }>()

// Last answer first (2026-11-11, owner: "tabs must feel instant"). A page that was open a moment ago used to
// start from nothing and show its skeleton again while the same request ran. peek(() => api.summary()) gives
// the last answer of that exact read for THIS sign-in (the key holds the token) if it is at most PEEK_MS old;
// the page shows it at once and its normal load replaces it a moment later. Every write empties the store,
// as does signing out. Never for alarms, the emergency state, screen sharing or sign-in (ALWAYS_LIVE), and a
// page must not use it to DECIDE anything (door, booking confirmation, commands) - only to draw.
const PEEK_MS = 60_000
let peeking: { hit: boolean; v: unknown } | null = null
export function peek<T>(call: () => Promise<T>): T | null {
  const box = { hit: false, v: null as unknown }
  peeking = box
  try { void call().catch(() => {}) } catch { /* a read that throws while peeking has nothing to show */ } finally { peeking = null }
  return box.hit ? box.v as T : null
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (peeking) {                                                   // runs before any await: nothing is sent
    const box = peeking
    if ((!init.method || init.method === 'GET') && !init.body && init.cache !== 'no-store' && !ALWAYS_LIVE.test(path)) {
      const old = lastOk.get(`${getToken() ?? ''} ${path}`)
      if (old && Date.now() - old.at < PEEK_MS) { box.hit = true; box.v = cloneData(old.v) }
    }
    return new Promise<T>(() => {})
  }
  if (init.cache === 'no-store') return send<T>(path, init)       // live state: never a shared / cached answer
  const read = (!init.method || init.method === 'GET') && !init.signal && !init.body
  if (!read) {
    shared.clear(); lastOk.clear()
    return send<T>(path, init).finally(() => shared.clear())
  }
  const key = `${getToken() ?? ''} ${path}`
  const hit = shared.get(key)
  if (hit && Date.now() - hit.at < (hit.ttl ?? SHARE_MS)) return hit.p.then(v => cloneData(v as T))
  if (typeof document !== 'undefined' && document.hidden && !ALWAYS_LIVE.test(path)) {
    const old = lastOk.get(key)
    if (old && Date.now() - old.at < HIDDEN_REUSE_MS) return cloneData(old.v as T)
  }
  const p = send<T>(path, init)
  p.then(v => { lastOk.set(key, { at: Date.now(), v }); if (lastOk.size > 300) lastOk.delete(lastOk.keys().next().value!) },
         () => { /* errors are handled by the caller */ })
  shared.set(key, { at: Date.now(), p })
  p.catch(() => shared.delete(key))
  if (shared.size > 200) for (const [k, v] of shared) if (Date.now() - v.at > (v.ttl ?? SHARE_MS)) shared.delete(k)
  return p.then(v => cloneData(v as T))
}

/** Start a page's first reads before it opens (sidebar hover / focus / touch; owner 2026-10-20: "I need
 *  speed"). The page's own identical GETs then get this answer - at most WARM_MS old, and like every
 *  shared read it is dropped by any write - instead of waiting ~100-150 ms after the click. */
const WARM_MS = 5000
export function warmGets(paths: string[]) {
  const token = getToken()
  if (!token) return
  for (const path of paths) {
    const key = `${token} ${path}`
    const hit = shared.get(key)
    if (hit && Date.now() - hit.at < (hit.ttl ?? SHARE_MS)) continue
    const p = send<unknown>(path)
    shared.set(key, { at: Date.now(), p, ttl: WARM_MS })
    p.catch(() => shared.delete(key))
  }
}

async function send<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(init.body && !(init.body instanceof FormData)
      ? { 'Content-Type': 'application/json' } : {}),
    ...(init.headers as Record<string, string> | undefined),
  }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  const res = await fetchRetrying(`/api${path}`, { ...init, headers })
  if (res.status === 401 && token) expired()
  if (!res.ok) throw await parseError(res)
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

const qs = (q: Record<string, unknown>) => {
  const p = new URLSearchParams()
  Object.entries(q).forEach(([k, v]) => {
    if (v === undefined || v === null || v === '') return
    if (Array.isArray(v)) v.forEach(x => p.append(k, String(x)))
    else p.set(k, String(v))
  })
  const s = p.toString()
  return s ? `?${s}` : ''
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })

/** Upload with progress. fetch() cannot report upload progress; XHR can. */
function upload<T>(path: string, form: FormData,
                   onProgress?: (fraction: number) => void): Promise<T> {
  shared.clear()                                       // a write: no read shared across it
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `/api${path}`)
    const token = getToken()
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`)
    xhr.upload.onprogress = e => {
      if (e.lengthComputable && onProgress) onProgress(e.loaded / e.total)
    }
    xhr.onload = async () => {
      shared.clear()
      if (xhr.status === 401 && token) { try { expired() } catch (e) { reject(e) } return }
      const res = new Response(xhr.responseText, { status: xhr.status })
      if (xhr.status >= 200 && xhr.status < 300) resolve(JSON.parse(xhr.responseText))
      else reject(await parseError(res))
    }
    xhr.onerror = () => reject(new ApiError(0, 'Network error while uploading'))
    xhr.send(form)
  })
}

/** Fetch a protected binary (photo, CSV) with the auth header. */
/** A live picture with ETag revalidation (2026-11-23): 304 -> blob null (the viewer keeps its picture, it is
 *  still current), 204 -> blob null (nothing yet). Other errors throw like fetchBlob. */
export async function fetchFrame(path: string, etag: string | null): Promise<{ blob: Blob | null; etag: string | null; status: number }> {
  const token = getToken()
  const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {}
  if (etag) headers['If-None-Match'] = etag
  const res = await fetch(`/api${path}`, { headers, cache: 'no-store' })
  if (res.status === 401 && token) expired()
  if (res.status === 304) return { blob: null, etag, status: 304 }
  if (!res.ok) throw await parseError(res)
  if (res.status === 204) return { blob: null, etag: null, status: 204 }
  return { blob: await res.blob(), etag: res.headers.get('ETag'), status: res.status }
}

export async function fetchBlob(path: string): Promise<Blob> {
  const token = getToken()
  const res = await fetch(`/api${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {} })
  if (res.status === 401 && token) expired()
  if (!res.ok) throw await parseError(res)
  return res.blob()
}

export interface AlertQuality {
  incidents: number; reports: number; grouped_share: number; repeat_rows: number; distinct_conditions: number
  by_severity: Record<string, number>; noisy_devices: { device_id: number | null; device?: string; reports: number }[]
  top_conditions: { fingerprint: string; title: string; rows: number; reports: number; reopened: number }[]
  reopened_incidents: number; time_to_acknowledge_s_median: number | null
  time_to_resolve_s_median: { by_staff: number | null; condition_cleared: number | null }; open: number
  storms: { minute: string; new_incidents: number }[]
}
export interface QueryReport {
  since_s: number; slow_threshold_ms: number; statements: number; queries: number; slow: number
  top: { statement: string; n: number; total_ms: number; mean_ms: number; p95_ms: number | null; max_ms: number; slow: number }[]
}
export interface Investigation {
  incident: number; generated_at: string; statement: string; earliest_warning: string; unknowns: string[]
  hypotheses: { id: string; title: string; supporting: string[]; contradicting: string[]; confidence: string; checks: string[] }[]
  affected_components: { node: string; name: string; state: string }[]
  related_incidents: { id: number; title: string; at: string }[]
  suggestions: { action: string; text: string; policy: { result: string; reason: string } }[]
}
export interface RelNode {
  key: string; name: string; kind: string; state: string; evidence: string; detail: string
  needs: { node: string; inferred: boolean }[]; needed_by: string[]; physical?: string | null; control?: string
  last_ok?: string | null; failing_since?: string | null; guidance?: string | null; device_uid?: string; open_alerts?: number
}
export interface RelGraph { generated_at: string; nodes: RelNode[]; summary: Record<string, number>
  likely_roots: { node: string; name: string; state: string; also_failing_because_of_it: string[] }[] }
export interface WhatIf { kind: string; node: string; name: string; affected: { node: string; name: string; now: string }[]
  expected_alerts: string[]; recovery_order: string[]; note: string }
export interface DriftFinding { id: string; component: string; expected: unknown; actual: unknown; severity: string; impact: string
  class: string; remediation: string; approval_required: boolean; detected_at: string
  accepted?: { reason: string; owner: string; expires_at: string | null; accepted_at: string } }
export interface DriftReport { baseline_version: string; checked_at: string; findings: DriftFinding[]; compliant: boolean
  summary: Record<string, number>; auto_correct_whitelist: string[]; history: { at: string; ids: string[] }[] }
export interface PerfRoute { route: string; n: number; p50: number | null; p95: number | null; p99: number | null; errors_5xx: number }
export interface PerfReport {
  summary: { since_s: number; requests: number; p50: number | null; p95: number | null; p99: number | null; routes: PerfRoute[] }
  regressions: { route: string; baseline_p95: number; current_p95: number; change_pct: number; samples: { baseline: number; current: number }; note: string }[]
  objectives: { key: string; objective: string; samples: number; window_s: number; met: boolean | null; error_budget_used: number | null
    measured_p95_ms?: number | null; within_target_share?: number | null; measured?: number | null }[]
  baseline: { captured_at: string | null; note: string; compare: { route: string; baseline_p95: number; current_p95: number; change_pct: number }[] }
  db_pool: { size: number; checked_out: number; overflow: number }
}

/** A lab PC as seen on the lab LAN by tools/lan_presence (no agent needed); null = not checked. */
export type PcLan = { present: boolean; ip: string | null; mac: string | null; via: 'ping' | 'arp' | 'none'
  since: string; checked_at: string }

/** The master = the admin who signed in last (any device); pc = the lab PC they sit at, if its agent proved it. */
export type MasterNow = { user_name: string | null; device: string | null; pc: string | null; pc_name: string | null
  since: string | null }

export type ShareRequest = { id: number; user_id: number; name: string; device_id: number | null; pc_name: string | null
  status: 'PENDING' | 'ACCEPTED' | 'REJECTED' | 'EXPIRED'; at: number }

export const api = {
  /** the last answer of a read, if fresh (see peek above): for a page's first paint only */
  peek,
  // answer feedback (2026-10-27): optional thumbs up / down, stored locally and anonymised for review
  aiFeedback: (b: { question: string; answer: string; rating: 'up' | 'down'; route: 'instant' | 'model' | 'routed' | 'knowledge' | 'live'; intent?: string | null }) =>
    post<{ ok: boolean }>('/ai/feedback', b),
  login: (email: string, password: string) =>
    post<{ access_token: string; role: Role; user_id: number; full_name: string }>(
      '/auth/login', { email, password }),
  me: () => request<User>('/auth/me'),
  myDoorQr: () => request<{ active: boolean; issued_at?: string | null }>('/auth/me/door-qr'),
  createMyDoorQr: () => post<{ payload: string; png_base64: string | null; message: string }>('/auth/me/door-qr'),
  revokeMyDoorQr: () => request<{ revoked: number }>('/auth/me/door-qr', { method: 'DELETE' }),
  signupConfig: () => request<{ enabled: boolean; email_domains: string[]; requires_approval: boolean }>(
    '/auth/signup-config'),
  signup: (u: { email: string; username: string; full_name: string; password: string; student_id?: string; department?: string }) =>
    post<{ pending_approval: boolean; message?: string; access_token?: string }>('/auth/signup', u),

  // --- labs
  labs: () => request<Lab[]>('/labs'),
  labsOverview: () => request<LabOverview[]>('/labs/overview'),
  evaluation: () => request<{ updated: string; hardware: string; labels: Record<string, string>
    groups: { name: string; rows: { metric: string; before: string; after: string; label: string; source: string }[] }[] }>('/reliability/evaluation'),
  labsHealth: () => request<{ lab_id: number; lab_code: string; lab_name: string; score: number | null
    band: 'GOOD' | 'FAIR' | 'POOR' | 'UNKNOWN'; coverage: number; weakest: string | null
    parts: Record<string, { value: number | null; weight: number; evidence: string }> }[]>('/labs/health'),
  labsHeadcount: () => request<{ lab_id: number; lab_code: string; lab_name: string; door_inside: number
    names: { name: string; role: string; entered_at: number }[]; camera_people: number | null
    cameras: { camera: string; online: boolean | null; people: number | null }[]; note: string; at: number; advisory: string }[]>('/labs/headcount'),
  lab: (id: number) => request<LabStatus>(`/labs/${id}`),
  // administrators: correct a lab's details (audited); the code never changes
  updateLab: (id: number, changes: { name?: string; description?: string; location?: string; capacity?: number }) =>
    request<Lab>(`/labs/${id}`, { method: 'PATCH', body: JSON.stringify(changes) }),
  labActivity: (id: number, limit = 80) =>
    request<AccessEvent[]>(`/labs/${id}/activity?limit=${limit}`),
  labSensors: (id: number) => request<unknown[]>(`/labs/${id}/sensors`),
  labEnvironment: (id: number) => request<LabEnvironment>(`/labs/${id}/environment`),
  allEnvironments: (fresh = false) => request<{ lab: Pick<Lab, 'id' | 'code' | 'name'>; env: LabEnvironment }[]>('/labs/environment/all', fresh ? { cache: 'no-store' } : undefined),
  activeHazards: () => request<ActiveHazard[]>('/labs/hazards/active'),
  labIssues: (id: number) => request<LabIssueBrief[]>(`/labs/${id}/issues`),
  availability: (id: number, start: string, end: string) =>
    request<BookingSlot[]>(`/labs/${id}/availability${qs({ start, end })}`),

  // --- bookings
  bookings: (q: { lab_id?: number; user_id?: number; status?: string;
                  from?: string; to?: string } = {}) =>
    request<Booking[]>(`/bookings${qs(q)}`),
  booking: (id: number) => request<Booking>(`/bookings/${id}`),
  createBooking: (b: { lab_id: number; start_time: string; end_time: string;
                       reason: string; user_id?: number; equipment?: BookingEquipmentChoice }) =>
    post<Booking>('/bookings', b),
  bookingEquipmentOptions: (lab_id: number, start_time: string, end_time: string) =>
    request<EquipmentOptions>(`/bookings/equipment-options${qs({ lab_id: String(lab_id), start_time, end_time })}`),
  cancelBooking: (id: number) => post<Booking>(`/bookings/${id}/cancel`),
  confirmBooking: (id: number) => post<Booking>(`/bookings/${id}/confirm`),
  rejectBooking: (id: number, note = '') => post<Booking>(`/bookings/${id}/reject`, { note }),
  qr: (id: number) => request<QrPayload>(`/bookings/${id}/qr`),
  trace: (id: number) => request<BookingTrace>(`/bookings/${id}/trace`),

  // --- access
  events: (q: Record<string, string | number | boolean | string[] | undefined> = {}) =>
    request<AccessEvent[]>(`/access-events${qs(q)}`),
  sessions: (q: { lab_id?: number; open_only?: boolean; limit?: number } = {}) =>
    request<Session[]>(`/access-sessions${qs(q)}`),
  session: (id: number) => request<SessionTrace>(`/access-sessions/${id}`),
  sessionLookup: (userId: number, labId: number, at: string) =>
    request<{ session_id: number | null }>(
      `/access-sessions/lookup${qs({ user_id: userId, lab_id: labId, at })}`),
  exportEventsPath: (labId?: number) =>
    `/access-events/export${labId ? `?lab_id=${labId}` : ''}`,

  // --- operations
  summary: () => request<Summary>('/summary'),
  users: () => request<User[]>('/users'),
  createUser: (u: Partial<User> & { password: string }) =>
    post<User>('/auth/register', u),
  myAccessSetup: () => request<AccessSetup>('/auth/me/access-setup'),
  userAccessSetup: (id: number) => request<AccessSetup>(`/users/${id}/access-setup`),
  nextAuthSubject: () => request<{ auth_subject: string | null }>('/users/next-auth-subject'),
  monitor: () => request<{ generated_at: string; labs: MonitorTile[] }>('/monitor'),
  // Emergency tab (admin): the token comes from the password, for a few minutes.
  emergencySession: (password: string) =>
    post<{ token: string; expires_at: string }>('/emergency/session', { password }),
  emergencyActive: () => request<EmergencyBroadcast[]>('/emergency/active'),
  emergencyStatus: () => request<{ password_set: boolean; labs: EmergencyLab[]
    pcs: { total: number; locked: number; master: number } }>('/emergency/status'),
  emergencyAct: (token: string, labId: number, a: EmergencyAction) =>
    request<EmergencyState>(`/emergency/labs/${labId}`, { method: 'POST', body: JSON.stringify(a),
      headers: { 'X-Emergency-Token': token } }),
  emergencyNormal: (token: string, labId: number) =>
    request<EmergencyState>(`/emergency/labs/${labId}/normal`, { method: 'POST',
      headers: { 'X-Emergency-Token': token } }),
  emergencyPcs: (token: string, a: { action: 'LOCK' | 'UNLOCK' | 'MESSAGE'; text?: string; include_master?: boolean }) =>
    request<{ done: number }>('/emergency/pcs', { method: 'POST', body: JSON.stringify(a),
      headers: { 'X-Emergency-Token': token } }),
  emergencyPassword: (token: string, new_password: string) =>
    request<{ ok: boolean }>('/emergency/password', { method: 'PUT', body: JSON.stringify({ new_password }),
      headers: { 'X-Emergency-Token': token } }),
  masterNonce: () => request<{ nonce: string }>('/equipment/master/nonce'),
  masterClaim: (b: { device_label: string; device_uid?: string; nonce?: string; proof?: string }) =>
    post<MasterNow>('/equipment/master/claim', b),
  master: () => request<MasterNow>('/equipment/master'),
  setMasterPc: (id: number, is_master: boolean) =>
    request<{ device_id: number; is_master_pc: boolean }>(`/equipment/${id}/master`,
      { method: 'PUT', body: JSON.stringify({ is_master }) }),
  // Security camera (fixed, lab corner): frames come through the portal.
  securityCameras: () => request<SecurityCamera[]>('/security/cameras'),
  securityZones: (cam: number) => request<SecurityZone[]>(`/security/cameras/${cam}/zones`),
  addSecurityZone: (cam: number, z: SecurityZoneIn) => post<SecurityZone>(`/security/cameras/${cam}/zones`, z),
  dataMode: () => request<{ mode: Provenance; experiment_id: number | null }>('/system/data-mode'),
  setDataMode: (mode: Provenance) =>
    request<{ mode: Provenance }>('/system/data-mode', { method: 'PUT', body: JSON.stringify({ mode }) }),
  experiments: (labId?: number) => request<Experiment[]>(`/experiments${labId ? `?lab_id=${labId}` : ''}`),
  experiment: (id: number) => request<Experiment>(`/experiments/${id}`),
  createExperiment: (e: Partial<Experiment>) => post<Experiment>('/experiments', e),
  startExperiment: (id: number) => post<Experiment>(`/experiments/${id}/start`),
  stopExperiment: (id: number, body: { actual_result: string; result: string | null; notes?: string }) =>
    post<Experiment>(`/experiments/${id}/stop`, body),
  addTrial: (id: number, t: Partial<ExperimentTrial>) => post<ExperimentTrial>(`/experiments/${id}/trials`, t),
  /** Monitors / laptops the detector finds now, numbered after the saved boxes (nothing saved). */
  robots: () => request<Robot[]>('/robots'),
  /** Long frames seen in this browser (lib/jankProbe.ts) - staff only, kept in server memory. */
  uiperfReport: (r: unknown) => post<{ ok: boolean }>('/uiperf/report', r),
  robot: (id: number) => request<RobotDetail>(`/robots/${id}`),
  workcells: (key: 'UR5E' | 'FANUC') =>
    request<{ name: string; data: import('../components/robot/workcell').Workcell; saved_at: string; version_id: number }[]>(`/workcell/${key}`),
  saveWorkcell: (key: 'UR5E' | 'FANUC', name: string, data: import('../components/robot/workcell').Workcell) =>
    request<{ name: string; version_id: number }>(`/workcell/${key}/${encodeURIComponent(name)}`, { method: 'PUT', body: JSON.stringify(data) }),
  // 2026-10-29 (owner): monitoring only - the robot control calls (request / home / stop / recover / release) were removed
  robotEvents: (id: number, limit = 100) => request<RobotEventRow[]>(`/robots/${id}/events?limit=${limit}`),
  robotMovements: (id: number, limit = 30) => request<RobotEventRow[]>(`/robots/${id}/movements?limit=${limit}`),
  robotMovement: (id: number, eventId: number) =>
    request<RobotEventRow & { trajectory: { t: number[]; q: number[][] } }>(`/robots/${id}/movements/${eventId}`),
  calibrateHome: (id: number, body: { tolerance_deg?: number; note?: string }) =>
    post<{ version: number; home_q: number[] }>(`/robots/${id}/home`, body),
  systemServices: () => request<{ checked_at: string; services: ServiceHealth[] }>('/system/services'),
  metricRegistry: () => request<MetricDef[]>('/metrics/registry'),
  metricLatest: () => request<MetricLatest[]>('/metrics/latest'),
  metricHistory: (device: number, metric: string, period: string) =>
    request<MetricHistory>(`/metrics/history?device_id=${device}&metric=${encodeURIComponent(metric)}&period=${period}`),
  metricCoverage: (days: number) => request<MetricCoverage[]>(`/metrics/coverage?days=${days}`),
  metricDiagnose: (device: number) => request<Diagnosis>(`/metrics/diagnose/${device}`),
  metricTimeline: (hours: number, kinds: string) => request<MetricTimeline>(`/metrics/timeline?hours=${hours}&kinds=${kinds}`),
  systemHealth: () => request<{ checked_at: string; services: ServiceHealth[]; summary: Record<string, number>
    data_sources: Record<string, { source: string; last: string | null; state: string; records: number }>
    backup: Record<string, unknown> | null }>('/system/health'),
  securityIdentity: (cam: number) => request<IdentityEvidence>(`/security/cameras/${cam}/identity`),
  securitySuggestions: (cam: number) => request<EquipmentSuggestion[]>(`/security/cameras/${cam}/suggestions`),
  // Recording (administrators): the video stays on the laptop.
  recordingStatus: (cam: number) => request<RecordingStatus>(`/security/cameras/${cam}/recording`),
  recordingSwitch: (cam: number, action: 'start' | 'stop') =>
    post<{ ok: boolean; file?: string; duration_s?: number; size_bytes?: number }>(`/security/cameras/${cam}/recording/${action}`),
  datasetStatus: (cam: number) => request<{ collecting: boolean; started_by: string; saved_this_run: number
    skipped_unchanged: number; total: number; interval_s: number; max_pictures: number }>(`/security/cameras/${cam}/dataset`),
  datasetSwitch: (cam: number, action: 'start' | 'stop') =>
    post<{ ok: boolean; saved?: number }>(`/security/cameras/${cam}/dataset/${action}`),
  recordings: (cam: number) => request<{ items: Recording[]; free_gb: number }>(`/security/cameras/${cam}/recordings`),
  recordingDelete: (cam: number, file: string) =>
    post<{ ok: boolean }>(`/security/cameras/${cam}/recordings/${encodeURIComponent(file)}/delete`),
  recordingLink: (cam: number, file: string) =>
    post<{ url: string; expires_at: string }>(`/security/cameras/${cam}/recordings/${encodeURIComponent(file)}/link`),
  updateSecurityZone: (cam: number, id: number, z: SecurityZoneIn) =>
    request<SecurityZone>(`/security/cameras/${cam}/zones/${id}`, { method: 'PUT', body: JSON.stringify(z) }),
  deleteSecurityZone: (cam: number, id: number) =>
    request<void>(`/security/cameras/${cam}/zones/${id}`, { method: 'DELETE' }),
  acceptSecurityZone: (cam: number, id: number) => post<SecurityZone>(`/security/cameras/${cam}/zones/${id}/accept`),
  securityEvents: (q: { lab_id?: number; open_only?: boolean; limit?: number } = {}) =>
    request<SecurityEvent[]>(`/security/events${qs(q)}`),
  ackSecurityEvent: (id: number) => post<SecurityEvent>(`/security/events/${id}/ack`),
  inventoryBins: (fresh = false) => request<InventoryBin[]>('/inventory/bins', fresh ? { cache: 'no-store' } : undefined),
  equipment: () => request<{
    device_id: number; device_uid: string; kind: 'ROBOT' | 'PC'; name: string; asset_tag: string | null
    lab_code: string | null; online: boolean | null; last_seen_at: string | null
    state: 'RUNNING' | 'IDLE' | 'FAULT' | null; since: string | null; detail: Record<string, unknown>
    user_name: string | null; booking_id: number | null; mode: PcMode
    running_today_s: number; open_violations: number; is_master_pc: boolean
    lan: PcLan | null }[]>('/equipment'),
  equipmentViolations: () => request<{ id: number; device_uid: string; kind: string; detail: string
    os_user: string | null; reviewed: boolean; created_at: string }[]>('/equipment/violations'),
  setEquipmentMode: (id: number, mode: PcMode, exam_url?: string) =>
    request<{ device_id: number; mode: string; exam_url?: string | null }>(`/equipment/${id}/mode`,
      { method: 'PUT', body: JSON.stringify({ mode, ...(exam_url ? { exam_url } : {}) }) }),
  // A student asks to share their lab PC's screen; an admin accepts (to everyone / staff only) or rejects.
  shareNonce: () => request<{ nonce: string }>('/equipment/share-requests/nonce'),
  shareAsk: (b: { device_uid?: string; nonce?: string; proof?: string }) => post<ShareRequest>('/equipment/share-requests', b),
  shareMine: () => request<{ request: ShareRequest | null; presenting: boolean }>('/equipment/share-requests/mine', { cache: 'no-store' }),
  shareStopMine: () => post<BroadcastState>('/equipment/share-requests/mine/stop', {}),
  shareRequests: () => request<ShareRequest[]>('/equipment/share-requests', { cache: 'no-store' }),
  shareDecide: (id: number, accept: boolean, audience: 'all' | 'staff' = 'all') =>
    post<{ request: ShareRequest }>(`/equipment/share-requests/${id}`, { accept, audience }),
  // Admin master PC (System 1): screen view while staff watch, and messages.
  pcScreenStart: (id: number, opts?: { monitor: number; quality: number; fps: number }) =>
    post<{ watching: boolean }>(`/equipment/${id}/screen/start`, opts),
  pcScreenStop: (id: number) => post<{ watching: boolean }>(`/equipment/${id}/screen/stop`),
  pcAction: (id: number, body: { action: string; app?: string; confirmed?: boolean }) =>
    post<PcAction>(`/equipment/${id}/action`, body),
  broadcastStart: (source: 'browser' | 'master_pc', title = '', targets: number[] | null = null) =>
    post<BroadcastState>('/equipment/broadcast/start', { source, title, targets }),
  broadcastStop: () => post<BroadcastState>('/equipment/broadcast/stop'),
  broadcastStatus: () => request<BroadcastState>('/equipment/broadcast/status', { cache: 'no-store' }),
  scanRegistry: () => request<{ prefix: string; assets: ScanRegistryItem[] }>('/scan/registry'),
  scanGuides: () => request<{ guides: ScanGuide[] }>('/scan/guides'),
  scanAsset: (code: string) => request<ScanCard>(`/scan/asset?code=${encodeURIComponent(code)}`, { cache: 'no-store' }),
  reportCatalogue: () => request<{ kind: string; title: string; description: string; source: string }[]>('/reports-center'),
  reportCenter: (kind: string, start: string, end: string) => request<{
    kind: string; title: string; description: string; source: string; start: string; end: string; generated_at: string
    columns: string[]; rows: Record<string, unknown>[]; count: number; truncated: boolean; warnings: string[]
  }>(`/reports-center/${kind}?start=${start}&end=${end}`),
  reportTimeline: (days: number, sources = '') => request<{
    items: { time: string; source: string; kind: string; summary: string; person: string | null; lab: string | null; ref: string; group: number | null }[]
    count: number; note: string; co_occurrence_window_s: number
  }>(`/reports-center/timeline?days=${days}${sources ? `&sources=${sources}` : ''}`),
  inventoryDiscrepancies: () => request<{ note: string; bins: {
    bin_id: number; bin: string; item: string; measured_qty: number | null; measured_error: number | null; last_measured_at: string | null
    last_count: number | null; last_count_at: string | null; net_since_count: number; transactions_since_count: number
    unattributed_withdrawals: number; expected_qty: number | null; difference: number | null; status: string }[] }>('/reports-center/inventory-discrepancies'),
  /** The Incidents list (2026-11-18: view=summary - only the fields the rows draw; polled every 20 s. The drawer
   *  reads detail / resolution / fingerprint from incident(id). `before` = next_cursor of the previous page). */
  incidents: (f: { state?: string; severity?: string; q?: string; before?: string }) => request<{ incidents: { id: number; code: string; title: string; severity: string; state: string; lab: string | null
    device: string | null; created_at: string; owner: string | null; escalate: boolean; provenance?: string | null; occurrences?: number
    last_seen_at?: string; reopened_count?: number; escalation_reason?: string | null }[];
    counts: Record<string, number>; escalations: number; reports?: number; total?: number; truncated?: boolean; next_cursor?: string | null }>(
    `/incidents${qs({ state: f.state, severity: f.severity, q: f.q, view: 'summary', before: f.before })}`),
  incident: (id: number) => request<{ id: number; code: string; title: string; detail: string; severity: string; state: string; lab: string | null
    device: string | null; source: string; created_at: string; acknowledged_at: string | null; acknowledged_by: string | null
    owner: string | null; owner_id: number | null; resolved_at: string | null; resolved_by: string | null; resolution: string | null; escalate: boolean; provenance?: string | null; occurrences?: number; last_seen_at?: string; reopened_count?: number; escalation_reason?: string | null; fingerprint?: string | null } & { facts: string[]; related_note: string
    related: { time: string; source: string; kind: string; summary: string; person: string | null; ref: string }[]
    notes: { id: number; kind: string; text: string; by: string | null; at: string; label?: string }[] }>(`/incidents/${id}`),
  // ---- Reliability centre (2026-10-18) ----
  incidentQuality: (days = 30) => request<AlertQuality>(`/incidents/quality?days=${days}`),
  investigate: (id: number) => request<Investigation>(`/reliability/incidents/${id}/investigate`),
  relGraph: () => request<RelGraph>('/reliability/graph'),
  relWhatIf: (node: string) => post<WhatIf>('/reliability/graph/whatif', { node }),
  relDrift: () => request<DriftReport>('/reliability/drift'),
  relDriftAccept: (id: string, reason: string, days?: number) => post<unknown>('/reliability/drift/accept', { id, reason, days }),
  relPerformance: () => request<PerfReport>('/reliability/performance'),
  relQueries: () => request<QueryReport>('/reliability/queries', { cache: 'no-store' }),
  relBaseline: () => post<{ captured_at: string; requests: number; routes: number }>('/reliability/performance/baseline'),
  relPolicy: () => request<{ rules: { action: string; automatic: string; on_request: string; role: string; why: string }[]; results: string[] }>('/reliability/policy'),
  relDiagnose: () => post<{ ran_ms: number }>('/reliability/diagnose', { check: 'services' }),
  relCapacity: () => request<{ warnings: string[]; disk: { total_gb: number; free_gb: number; used_pct: number; where: string } | null
    database_mb: number; largest_tables: { table: string; mb: number }[]; retention: string }>('/reliability/capacity'),
  relBackups: () => request<{ backup: Record<string, unknown>; restore_drill: Record<string, unknown> | null; how: string }>('/reliability/backups'),
  relBriefing: () => request<{ generated_at: string; note: string; items: { id: string; priority: number; kind: string; title: string
    evidence: string[]; link: string; uncertainty: string | null; repeated: boolean }[] }>('/reliability/briefing'),
  incidentAction: (id: number, body: { action: string; text?: string; owner_id?: number }) =>
    post<Awaited<ReturnType<typeof api.incident>>>(`/incidents/${id}/actions`, body),
  anomalies: () => request<{ generated_at: string; ml_status: string; not_covered: string
    findings: { layer: string; kind: string; severity: string; signal: string; observed: string; expected: string; window: string
      confidence: string; explanation: string; source: string; device: string; lab: string | null; metric: string; evaluated_at: string; stale: boolean }[]
    evaluated: { device: string; metric: string; readings: number; baseline?: unknown }[] }>('/analytics/anomalies'),
  raiseAnomaly: (index: number) => post<{ created: boolean; incident_id: number }>(`/analytics/anomalies/raise?index=${index}`),
  assetLifecycle: () => request<{ count: number; flagged: number; note: string; assets: {
    id: number; asset_tag: string; name: string; category: string | null; lab: string | null; status: string; holder: string | null
    checked_out_at: string | null; due_back: string | null; last_inspected_at: string | null; next_maintenance_at: string | null
    open_issues: number; last_movement: string | null; checkouts: number; flags: string[] }[] }>('/reports-center/asset-lifecycle'),
  pcActions: (id: number) => request<{ apps: string[]; actions: PcAction[] }>(`/equipment/${id}/actions`),
  pcMessage: (id: number, text: string, expiresMinutes?: number) =>
    post<DeviceCommand>(`/equipment/${id}/message`, { text, expires_minutes: expiresMinutes || undefined }),
  pcMessageClear: (id: number) => post<{ cleared: boolean }>(`/equipment/${id}/message/clear`, {}),
  /** `fresh`: skip the 1 s shared-read window - a live push (reusable_update) must not get the answer of the fetch
   *  that ran a moment before it (e2e/live_bin.mjs, 2026-11-16: the card stayed "Bin offline" after a scan). */
  binItems: (labId: number, fresh = false) =>
    request<{ bin_online: boolean; bin_device: string | null; inside: boolean; items: BinItem[] }>(
      `/reusable/items?lab_id=${labId}`, fresh ? { cache: 'no-store' } : undefined),
  staffTakeFromBin: (assetIds: number[], userId: number) =>
    post<DeviceCommand & { message: string }>('/reusable/staff-checkout', { asset_ids: assetIds, user_id: userId }),
  staffReturnToBin: (assetId: number, note: string) =>
    post<{ asset_id: number; status: string }>('/reusable/staff-return', { asset_id: assetId, note }),
  takeFromBin: (assetId: number) =>
    post<DeviceCommand & { message: string }>('/reusable/checkout', { asset_id: assetId }),
  setItemMass: (assetId: number, unit_mass_g: number | null) =>
    request<{ asset_id: number; unit_mass_g: number | null }>(
      `/reusable/assets/${assetId}/mass`, { method: 'PUT', body: JSON.stringify({ unit_mass_g }) }),
  binLidAlarms: () => request<{ kind: string; lab_id: number; lab_code: string; title: string; detail: string; at: string;
    alert_id: number }[]>('/reusable/lid-alarms', { cache: 'no-store' }),
  binReconcile: (labId: number) => request<{ weight_g: number | null; expected_g: number; missing_g: number | null;
    extra_g: number | null; zero_off_g: number | null; unknown_mass: string[]; online: boolean;
    last_change?: { grams: number | null; text: string; at: string } | null; scale_ok?: boolean;
    out_by_weight: { asset_id: number; asset_tag: string; name: string; mass_g: number | null }[];
    candidates: { asset_id: number; asset_tag: string; name: string; mass_g: number }[] }>(`/reusable/reconcile?lab_id=${labId}`,
    { cache: 'no-store' }),            // AUD-20: live numbers, never the 1 s shared read
  enrollBinTag: (assetId: number) =>
    post<DeviceCommand & { message: string }>(`/reusable/assets/${assetId}/enroll-tag`, {}),
  removeBinItem: (assetId: number) =>
    post<{ asset_id: number; asset_tag: string; status: string }>(`/reusable/assets/${assetId}/remove`, {}),
  tareReusableBin: (labId: number) =>
    post<DeviceCommand & { message: string }>('/reusable/tare', { lab_id: labId }),
  lastUnknownTag: () => request<{ nfc_uid: string; device_uid: string; at: string } | null>('/reusable/last-unknown'),
  assignTag: (assetId: number, nfc_uid: string | null) =>
    request<{ asset_id: number; asset_tag: string; nfc_uid: string | null }>(
      `/reusable/assets/${assetId}/tag`, { method: 'PUT', body: JSON.stringify({ nfc_uid }) }),
  createBin: (b: { code: string; lab_id: number; item_name: string; reorder_qty?: number | null }) =>
    post<InventoryBin>('/inventory/bins', b),
  updateBin: (id: number, b: Partial<Pick<InventoryBin, 'item_name' | 'tare_g' | 'unit_mass_g' |
    'noise_g' | 'min_change_g' | 'reorder_qty' | 'notes' | 'is_active'>>) =>
    request<InventoryBin>(`/inventory/bins/${id}`, { method: 'PATCH', body: JSON.stringify(b) }),
  binHistory: (id: number, hours = 168) =>
    request<{ bin: InventoryBin; measurements: { mass_g: number; at: string }[]; transactions: InventoryTx[] }>(
      `/inventory/bins/${id}/history?hours=${hours}`),
  zeroBin: (id: number) =>
    post<InventoryBin & { zero_offset_g: number; zeroed_by: 'node' | 'portal' }>(`/inventory/bins/${id}/zero`, {}),
  // Guided calibration (2026-11-20): the node's LCD shows the same step + countdown.
  binCalStart: (id: number, item_name?: string) =>
    post<BinCalibration>(`/inventory/bins/${id}/calibration`, item_name ? { item_name } : {}),
  binCalStatus: (id: number) => request<BinCalibration>(`/inventory/bins/${id}/calibration`),
  binCalFinish: (id: number, pieces: number) =>
    post<BinCalibration & { bin: InventoryBin }>(`/inventory/bins/${id}/calibration/finish`, { pieces }),
  binItemSelect: (binId: number, itemId: number, count?: number) =>
    post<InventoryBin>(`/inventory/bins/${binId}/items/${itemId}/select`, count === undefined ? {} : { count }),
  binItemRemove: (binId: number, itemId: number) =>
    post<BinItemProfile[]>(`/inventory/bins/${binId}/items/${itemId}/remove`, {}),
  binCalCancel: (id: number) =>
    request<{ cancelled: boolean }>(`/inventory/bins/${id}/calibration`, { method: 'DELETE' }),
  cameraKnown: (deviceId: number) =>
    request<{ label: string; name: string; role: string | null }[]>(`/security/cameras/${deviceId}/known`),
  confirmPerson: (deviceId: number, track_id: number, label: string, new_name = '') =>
    post<{ ok: boolean; name: string }>(`/security/cameras/${deviceId}/confirm`, { track_id, label, new_name }),
  recordBinCount: (id: number, actual_count: number, note = '', recalibrate = false) =>
    post<{ estimate: number | null; actual_count: number; error: number | null; mass_g: number | null;
           recalibrated: boolean; tare_g: number | null }>(
      `/inventory/bins/${id}/count`, { actual_count, note, recalibrate }),
  myFaceSubmission: () => request<FaceSubmission | null>('/auth/me/face-submission'),
  submitFacePhotos: (files: File[], onProgress?: (f: number) => void) => {
    const form = new FormData()
    files.forEach(f => form.append('files', f))
    return upload<FaceSubmission>('/auth/me/face-submission', form, onProgress)
  },
  withdrawFaceSubmission: () => post<FaceSubmission>('/auth/me/face-submission/withdraw'),
  pendingFaceSubmission: (userId: number) =>
    request<FaceSubmission | null>(`/users/${userId}/face/submission`),
  approveFaceSubmission: (id: number) => post<FaceSubmission>(`/face-submissions/${id}/approve`),
  /** Photo by photo (2026-10-20): accept | refuse | retake | auto (= skip: the system decides) for each photo. */
  reviewFaceSubmission: (id: number, photos: ('accept' | 'refuse' | 'retake' | 'auto')[], note?: string) =>
    post<FaceSubmission & { photos: { n: number; decision: string; used: boolean; why: string }[] }>(
      `/face-submissions/${id}/review`, { photos, note: note || undefined }),
  rejectFaceSubmission: (id: number, reason: string) =>
    post<FaceSubmission>(`/face-submissions/${id}/reject`, { reason }),
  retakeFaceSubmission: (id: number, reason: string) =>
    post<FaceSubmission>(`/face-submissions/${id}/retake`, { reason }),
  waitingFaceSubmissions: () => request<FaceSubmission[]>('/face-submissions'),
  fingerprintEnroll: (id: number, force: boolean) =>
    post<DeviceCommand>(`/users/${id}/fingerprint/enroll`, { force }),
  // RFID card: the person taps it at the door; the controller stores it.
  cardEnroll: (id: number) => post<DeviceCommand>(`/users/${id}/rfid/enroll`, {}),
  cardRemove: (id: number, cardId?: number) => post<DeviceCommand>(`/users/${id}/rfid/remove`, cardId === undefined ? {} : { card_id: cardId }),
  userCards: (id: number) => request<{ id: number; uid_hex: string; label: string; issued_at: string }[]>(`/users/${id}/rfid`),
  // Face photos uploaded by staff: straight to the face server, nothing kept.
  // Door photo (2026-11-21): which photo the ACCESS GRANTED screen (door LCD + tablet) shows for this person.
  doorPhotoInfo: (id: number) => request<{ has_photo: boolean; source: string | null; how: string | null;
    candidates: string[]; training?: string[]; camera_live: boolean }>(`/users/${id}/door-photo`),
  doorPhotoChoose: (id: number, body: { from: 'candidate'; candidate: string } | { from: 'camera' }) =>
    post<{ ok: boolean }>(`/users/${id}/door-photo/choose`, body),
  doorPhotoUpload: (id: number, file: File) => {
    const form = new FormData()
    form.append('image', file)
    return upload<{ ok: boolean }>(`/users/${id}/door-photo/upload`, form)
  },
  faceUpload: (id: number, files: File[], onProgress?: (f: number) => void) => {
    const form = new FormData()
    files.forEach(f => form.append('files', f))
    return upload<{ sent: number; saved: number; samples: number; face_enrolled: boolean; message: string }>(
      `/users/${id}/face/upload`, form, onProgress)
  },
  deviceCommand: (id: number) => request<DeviceCommand>(`/device-commands/${id}`),
  cancelDeviceCommand: (id: number) => post<DeviceCommand>(`/device-commands/${id}/cancel`),
  faceStatus: (id: number) => request<FaceStatus>(`/users/${id}/face`),
  faceReset: (id: number) => post<{ reset: boolean; archived_to: string | null }>(`/users/${id}/face/reset`),
  faceAutoStart: (id: number, target: number) =>
    post<FaceAuto>(`/users/${id}/face/auto?target=${target}`),
  faceAuto: (id: number) => request<FaceAuto>(`/users/${id}/face/auto`),
  faceAutoStop: (id: number) => request<FaceAuto>(`/users/${id}/face/auto`, { method: 'DELETE' }),
  faceCapture: (id: number) =>
    post<{ saved: boolean; samples: number | null; message: string }>(`/users/${id}/face/capture`),
  faceFinish: (id: number) =>
    post<{ trained: boolean; samples: number; has_photo: boolean; face_enrolled_at: string }>(
      `/users/${id}/face/finish`),
  /** Admins: anyone; lab staff: students only. Takes effect at the next sign-in. */
  setUserPassword: (id: number, new_password: string) =>
    request<{ ok: boolean }>(`/users/${id}/password`, { method: 'PUT', body: JSON.stringify({ new_password }) }),
  removeUser: (id: number) => post<User>(`/users/${id}/remove`),
  updateUser: (id: number, u: Partial<User> & { fingerprint_enrolled?: boolean; face_enrolled?: boolean }) =>
    request<User>(`/users/${id}`, { method: 'PATCH', body: JSON.stringify(u) }),
  devices: (labId?: number) => request<Device[]>(`/devices${qs({ lab_id: labId })}`),
  renameDevice: (id: number, name: string) =>
    request<Device>(`/devices/${id}/name`, { method: 'PATCH', body: JSON.stringify({ name }) }),
  issueDeviceKey: (id: number) =>
    post<{ device_uid: string; device_key: string; note: string }>(`/devices/${id}/key`),
  createDevice: (d: { device_uid: string; name: string; device_type: string; lab_id: number;
                      ip_address?: string | null }) => post<Device>('/devices', d),
  createAsset: (a: { asset_tag: string; name: string; category: string; lab_id: number;
                     notes?: string; serial_number?: string | null;
                     next_maintenance_at?: string | null; bin_item?: boolean }) => post<Asset>('/assets', a),
  assets: (labId?: number, due?: boolean, fresh = false) =>
    request<Asset[]>(`/assets${qs({ lab_id: labId, due: due || undefined })}`, fresh ? { cache: 'no-store' } : undefined),
  asset: (id: number) => request<AssetDetail>(`/assets/${id}`),
  updateAsset: (id: number, body: { status?: string; notes?: string; name?: string;
                                    category?: string; serial_number?: string | null;
                                    next_maintenance_at?: string | null }) =>
    request<Asset>(`/assets/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  inspectAsset: (id: number, note: string, nextMaintenanceAt?: string | null) =>
    post<Asset>(`/assets/${id}/inspect`, { note, next_maintenance_at: nextMaintenanceAt || null }),
  checkoutAsset: (id: number) => post<Asset>(`/assets/${id}/checkout`),
  returnAsset: (id: number) => post<Asset>(`/assets/${id}/return`),
  alerts: (openOnly = false) => request<Alert[]>(`/alerts${qs({ open_only: openOnly })}`),
  resolveAlert: (id: number) => post<Alert>(`/alerts/${id}/resolve`),
  accessReport: (days = 7) =>
    request<{ lab: string; day: string; event: string; count: number }[]>(
      `/reports/access?days=${days}`),
  reports: (days = 30) => request<ReportsOverview>(`/reports/overview?days=${days}`),
  systemAnalytics: <T,>(days = 30) => request<T>(`/analytics/system?days=${days}`),
  operations: (days = 30, labId?: number) =>
    request<Operations>(`/analytics/operations${qs({ days, lab_id: labId })}`),
  trends: (weeks = 8, labId?: number) =>
    request<Trends>(`/analytics/trends${qs({ weeks, lab_id: labId })}`),
  exportCsvPath: (kind: 'bookings' | 'sessions' | 'events' | 'weekly', days = 90) =>
    `/analytics/export.csv${qs({ kind, days })}`,
  aiStatus: () => request<AiStatus>('/ai/status'),
  studentAiStatus: () => request<AiStatus>('/ai/student/status'),
  studentAiAsk: (question: string, history: { role: 'user' | 'assistant'; content: string }[] = []) =>
    post<AiAnswer>('/ai/student/ask', { question, history }),
  aiAsk: (question: string, history: { role: 'user' | 'assistant'; content: string }[] = []) =>
    post<AiAnswer>('/ai/ask', { question, history }),
  managementReport: (period: 'weekly' | 'monthly') => request<ManagementReport>(`/ai/report?period=${period}`),
  aiSummary: (kind: 'issues' | 'weekly') => post<AiAnswer>(`/ai/summaries/${kind}`),
  priorities: (limit = 20) =>
    request<{ open_issues: number; scoring: string[]; priorities: Priority[] }>(
      `/ai/maintenance-priorities${qs({ limit })}`),
  labTwin: (id: number) => request<LabTwin>(`/analytics/labs/${id}`),
  myStats: (days = 90) => request<MyStats>(`/analytics/me?days=${days}`),

  // --- issues
  issues: (q: Record<string, string | number | boolean | string[] | undefined> = {}) =>
    request<Issue[]>(`/issues${qs(q)}`),
  issue: (id: number) => request<IssueDetail>(`/issues/${id}`),
  issueSummary: (labId?: number) => request<IssueSummary>(`/issues/summary${qs({ lab_id: labId })}`),
  createIssue: (b: {
    lab_id: number; asset_id?: number | null; device_id?: number | null
    access_event_id?: number | null; category: IssueCategory
    severity: IssueSeverity; title: string; description: string
    additional_comments?: string }) => post<IssueDetail>('/issues', b),
  updateIssue: (id: number, b: Partial<Pick<Issue, 'severity' | 'category' | 'title' |
    'asset_id' | 'device_id' | 'resolution_notes'>>) =>
    request<IssueDetail>(`/issues/${id}`, { method: 'PATCH', body: JSON.stringify(b) }),
  acknowledgeIssue: (id: number) => post<IssueDetail>(`/issues/${id}/acknowledge`),
  assignIssue: (id: number, assignee_id: number | null) =>
    post<IssueDetail>(`/issues/${id}/assign`, { assignee_id }),
  setIssueStatus: (id: number, status: IssueStatus, note = '') =>
    post<IssueDetail>(`/issues/${id}/status`, { status, note }),
  resolveIssue: (id: number, resolution_notes: string) =>
    post<IssueDetail>(`/issues/${id}/resolve`, { resolution_notes }),
  closeIssue: (id: number, note = '') => post<IssueDetail>(`/issues/${id}/close`, { note }),
  reopenIssue: (id: number, note = '') => post<IssueDetail>(`/issues/${id}/reopen`, { note }),
  commentIssue: (id: number, body: string, is_internal = false) =>
    post<IssueComment>(`/issues/${id}/comments`, { body, is_internal }),
  uploadIssuePhotos: (id: number, files: File[], stage: PhotoStage = 'REPORT',
                      onProgress?: (f: number) => void) => {
    const form = new FormData()
    files.forEach(f => form.append('files', f, f.name))
    form.append('stage', stage)
    return upload<IssuePhoto[]>(`/issues/${id}/photos`, form, onProgress)
  },
  issuePhotoPath: (issueId: number, photoId: number, variant: 'full' | 'thumb' = 'full',
                   download = false) =>
    `/issues/${issueId}/photos/${photoId}/file${qs({ variant, download: download || undefined })}`,

  // --- notifications
  notifications: (unreadOnly = false, limit = 50) =>
    request<Notification[]>(`/notifications${qs({ unread_only: unreadOnly || undefined, limit })}`),
  unreadCount: () => request<{ unread: number }>('/notifications/unread-count'),
  /** one-time 30 s ticket for the live-updates socket: the sign-in token never goes into a URL */
  // review 2026-11-22 FE-2: a websocket (re)connect is not a write - going through request() cleared the shared
  // read caches (the "last answer first" cache) on every reconnect. send() keeps the same auth header, no cache clear.
  wsTicket: () => send<{ ticket: string }>('/auth/ws-ticket', { method: 'POST' }),
  markRead: (id: number) => post<Notification>(`/notifications/${id}/read`),
  markAllRead: () => post<{ updated: number }>('/notifications/read-all'),
  inbox: (q: { tab?: InboxTab; kind?: string; q?: string; offset?: number; limit?: number }) =>
    request<Inbox>(`/notifications/inbox${qs(q)}`),

  // --- system
  systemStatus: () => request<SystemStatus>('/system/status'),
  systemConfig: () => request<SystemConfig>('/system/config'),
}
