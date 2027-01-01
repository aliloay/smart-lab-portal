/**
 * The expanded live panel of the selected camera target (2026-10-27). Every number comes from the card's `live`
 * block (backend services/live_target.py) with its age and quality; nothing is estimated from the image.
 * Robot: six joint bars in the twin's own joint limits, velocity, TCP, controller modes, LIVE/STALE/OFFLINE.
 */
import { Link } from 'react-router-dom'
import { LiveBlock, ScanCard, ScanPerson } from '../../lib/api'
import { inOrder, inWords, shortLine } from '../../lib/readings'
import { MODELS } from '../robot/kinematics'
import { Chip } from '../ui'
import { GuideLines } from './GuideCard'

export const fmtAge = (s: number | null | undefined) => s == null ? 'never' : s < 90 ? `${Math.round(s)} s ago`
  : s < 5400 ? `${Math.round(s / 60)} min ago` : s < 172800 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} days ago`

const CONN_TONE: Record<string, 'ok' | 'warn' | 'bad' | 'idle'> = { LIVE: 'ok', STALE: 'warn', OFFLINE: 'bad', NO_TELEMETRY: 'idle' }
const CONN_WORD: Record<string, string> = { LIVE: 'live', STALE: 'old values', OFFLINE: 'offline', NO_TELEMETRY: 'no data' }
const PC_WORD: Record<string, string> = { RUNNING: 'in use', IDLE: 'free' }

export function RobotBars({ live, compact = false }: { live: Extract<LiveBlock, { type: 'robot' }>; compact?: boolean }) {
  const limits = (MODELS[(live.model ?? '').toUpperCase().includes('FANUC') ? 'FANUC' : 'UR5E'] ?? MODELS.UR5E).limitsDeg
  const dim = live.connection !== 'LIVE'
  if (!live.joints.length) return <div className="text-[13.5px] text-slate-400">No joint values in the robot's record.</div>
  return (
    <div className={`space-y-1 ${dim ? 'opacity-60 grayscale' : ''}`}>
      {live.joints.map(j => {
        const [lo, hi] = limits[j.index - 1] ?? [-360, 360]
        const pct = Math.max(0, Math.min(100, ((j.deg - lo) / (hi - lo)) * 100))
        const zero = ((0 - lo) / (hi - lo)) * 100
        const moving = j.vel_deg_s != null && Math.abs(j.vel_deg_s) >= 0.3
        return (
          <div key={j.index} className={`grid ${compact ? 'grid-cols-[52px_1fr_48px]' : 'grid-cols-[84px_1fr_60px_66px] text-[13px]'} items-center gap-1.5 text-[11.5px]`}>
            <span className={moving ? 'text-ok-soft font-semibold' : 'text-slate-300'}>{compact ? `J${j.index}` : `J${j.index} ${j.name}`}</span>
            <div className="relative h-2 rounded-full bg-ink-700 overflow-hidden" title={`${lo}° … ${hi}°`}>
              <div className="absolute top-0 bottom-0 w-px bg-slate-500/70" style={{ left: `${zero}%` }} />
              <div className={`absolute top-0 bottom-0 ${moving ? 'bg-ok' : 'bg-accent-400'} transition-[left,right] duration-300 ease-out`}
                   style={pct >= zero ? { left: `${zero}%`, right: `${100 - pct}%` } : { left: `${pct}%`, right: `${100 - zero}%` }} />
            </div>
            <span className="tnum text-right text-slate-100">{j.deg.toFixed(1)}°</span>
            {!compact && <span className={`tnum text-right ${moving ? 'text-ok-soft' : 'text-slate-500'}`}>
              {j.vel_deg_s == null ? '—' : `${j.vel_deg_s >= 0 ? '+' : ''}${j.vel_deg_s.toFixed(1)}°/s`}</span>}
          </div>)
      })}
    </div>)
}

export function LiveSummary({ live }: { live: LiveBlock }) {
  switch (live.type) {
    case 'robot':
      return <span className="inline-flex items-center gap-1"><Chip tone={CONN_TONE[live.connection]}>{CONN_WORD[live.connection] ?? live.connection.toLowerCase()}</Chip>
        {live.simulation && <Chip tone="warn">simulation</Chip>}</span>
    case 'consumables': {
      const b = live.bins[0]
      return b ? <span>{b.qty_est == null ? 'no count' : `~${b.qty_est} left`}{live.bins.length > 1 ? ` +${live.bins.length - 1} bins` : ''}</span> : null
    }
    case 'reusable_bin':
      return <span>{live.items.filter(i => i.status === 'AVAILABLE').length} available · {live.items.filter(i => i.status === 'CHECKED_OUT').length} out</span>
    case 'environment':
      return <span>{shortLine(live.readings)}</span>
    case 'door':
      return <span>door {live.door?.toLowerCase() ?? 'not reported'}</span>
    case 'pc':
      return <span>{live.online ? 'online' : 'offline'}{live.online && live.agent_state ? ` · ${PC_WORD[live.agent_state] ?? live.agent_state.toLowerCase()}` : ''}</span>
    default:
      return <span>{live.online ? 'online' : 'offline'}</span>
  }
}

export default function LiveTargetPanel({ card, person }: { card?: ScanCard | null; person?: ScanPerson | null }) {
  if (person && !card) return (
    <div className="card p-3.5 space-y-1.5">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-[15px] font-semibold text-white">{person.auth_subject} · {person.name}</span>
        <span className="ml-auto"><Chip tone="ok">face match{person.score != null ? ` ${Math.round(person.score * 100)}%` : ''}</Chip></span>
      </div>
      <div className="text-[14px] text-slate-300">{person.role.replace(/_/g, ' ').toLowerCase()}
        {person.department ? ` · ${person.department}` : ''}{person.student_id ? ` · ID ${person.student_id}` : ''}</div>
      <div className="text-[13.5px] text-slate-400">{person.inside_by_door ? 'Checked in at the lab door.' : 'Not checked in at the lab door.'}</div>
    </div>)
  if (!card) return null
  const live = card.live
  return (
    <div className="card p-3.5 space-y-2.5">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-[15px] font-semibold text-white">{card.name}</span>
        <span className="text-[13px] text-slate-400">{card.type}{card.lab_code ? ` · ${card.lab_code}` : ''}</span>
        <span className="ml-auto flex items-center gap-1.5">{live && <LiveSummary live={live} />}</span>
      </div>
      {live?.type === 'robot' && <>
        {live.connection !== 'LIVE' && <div className="text-[13.5px] text-warn-soft">
          {live.connection === 'NO_TELEMETRY' ? 'This robot has never sent data, so there are no live values.'
            : `Not live: the values are from ${fmtAge(live.telemetry_age_s)} and may not match the arm you see.`}</div>}
        <RobotBars live={live} />
        <details className="text-[13px] text-slate-400"><summary className="cursor-pointer">More values</summary>
          <div className="mt-1 space-y-0.5">
            <div>Data {fmtAge(live.telemetry_age_s)}{live.rate_hz ? `, ${live.rate_hz} times per second` : ''}</div>
            <div>State {live.state ?? 'not reported'}{live.control ? ` · control ${live.control}` : ''}{live.home ? ` · home ${live.home}` : ''}</div>
            <div>Robot mode {live.robot_mode ?? 'not reported'} · safety mode {live.safety_mode ?? 'not reported'}</div>
            {live.tcp && <div className="tnum">Tool at x {live.tcp.x_mm} · y {live.tcp.y_mm} · z {live.tcp.z_mm} mm
              ({live.tcp.rotation} {live.tcp.rx}, {live.tcp.ry}, {live.tcp.rz})</div>}
          </div></details>
      </>}
      {live?.type === 'consumables' && <ul className="space-y-1.5">
        {live.bins.map(b => <li key={b.code} className="rounded-lg border border-ink-600 px-2.5 py-1.5 text-[14px]">
          <div className="flex items-center gap-2"><span className="text-white">{b.item}</span>
            {b.low && <Chip tone="bad">low</Chip>}
            {b.quality !== 'VALID' && <span className="ml-auto"><Chip tone="warn">{b.quality.toLowerCase().replace('_', ' ')}</Chip></span>}</div>
          <div className="text-slate-300 tnum">{b.qty_est == null ? 'No count - not calibrated' : `≈ ${b.qty_est}${b.qty_err ? ` ± ${b.qty_err}` : ''} pieces`}
            {b.mass_g != null ? ` · ${b.mass_g.toFixed(1)} g` : ''}{b.reorder_qty != null ? ` · reorder at ${b.reorder_qty}` : ''}</div>
          <div className="text-[13px] text-slate-400">{b.qty_est == null ? 'Measured' : 'Estimated from the weight'} {fmtAge(b.age_s)}</div>
        </li>)}
        {!live.bins.length && <li className="text-[13.5px] text-slate-400">No bin is linked to this node.</li>}
      </ul>}
      {live?.type === 'reusable_bin' && <div className="space-y-1">
        <ul className="grid sm:grid-cols-2 gap-1 text-[14px]">
          {live.items.map(i => <li key={i.tag} className="flex items-center gap-2">
            <span className="text-slate-200">{i.name}</span>
            <Chip tone={i.status === 'AVAILABLE' ? 'ok' : i.status === 'CHECKED_OUT' ? 'warn' : 'idle'}>{i.status.toLowerCase().replace('_', ' ')}</Chip>
            {i.holder && <span className="text-slate-400">{i.holder}</span>}</li>)}
        </ul>
        <div className="text-[13px] text-slate-400">From the tag scans at the bin, not a look inside it.</div>
      </div>}
      {live?.type === 'environment' && <div className="space-y-1.5">
        <ul className="grid grid-cols-2 sm:grid-cols-3 gap-2">
          {inOrder(live.readings).map(r => { const w = inWords(r); return <li key={r.metric} className={`rounded-lg border px-2.5 py-1.5 ${w.danger ? 'border-bad/60 bg-bad/10' : 'border-ink-600'}`}>
            <div className="text-[13px] text-slate-400">{w.name}</div>
            <div className={`text-[15px] tnum ${w.danger ? 'text-bad-soft font-semibold' : 'text-white'}`}>{w.text}</div>
            {r.quality !== 'LIVE' && <div className="text-[13px] text-warn-soft">{fmtAge(r.age_s)}</div>}</li> })}
        </ul>
        {!live.readings.length && <div className="text-[13.5px] text-warn-soft">No values in the last 24 hours.</div>}
        {live.open_alerts.map((a, i) => <div key={i} className="text-[13.5px] text-bad-soft">{a.severity}: {a.title}</div>)}
      </div>}
      {live?.type === 'door' && <div className="text-[14px] text-slate-300">Door {live.door?.toLowerCase() ?? 'state not reported'}, controller
        {live.online ? ' online' : ' not reporting'}</div>}
      {live?.type === 'pc' && <div className="text-[14px] text-slate-300">{live.online ? 'Online' : 'Offline'}{live.online && live.agent_state ? `, ${PC_WORD[live.agent_state] ?? live.agent_state.toLowerCase()}` : ''}
        {live.os_user ? `, signed in: ${live.os_user}` : ''}</div>}
      {!live && card.facts.length > 0 && <ul className="text-[14px] space-y-0.5">{card.facts.map(f => <li key={f.label}>
        <span className="text-slate-400">{f.label}</span> <span className="text-slate-100">{f.value}</span></li>)}</ul>}
      {card.guide && <details className="text-[14px]" open={!live}>
        <summary className="cursor-pointer text-accent-300">What is it, and how do I use it?</summary>
        <div className="mt-1.5"><GuideLines g={card.guide} /></div></details>}
      <div className="flex flex-wrap gap-2 text-[13px] text-slate-400 items-center">
        <span>Last report {fmtAge(card.seconds_since_seen)}</span>
        <Link to={card.link} className="ml-auto btn-ghost btn-sm">Open in the portal</Link>
      </div>
    </div>)
}
