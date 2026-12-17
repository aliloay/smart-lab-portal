/**
 * Overall status, claiming only what the portal actually knows.
 *
 * API: the status request itself succeeded. Database: the API ran a query.
 * Live stream: this browser's socket is open. Controllers: heartbeats the
 * devices actually sent. A controller that has never reported is "no data",
 * not "offline" and not "healthy".
 */
import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, m as motion } from 'framer-motion'
import { Link } from 'react-router-dom'
import { Activity, ArrowRight, Bot, Camera, CheckCircle2, CircuitBoard, Monitor, PlugZap, TriangleAlert, type LucideIcon } from 'lucide-react'
import { SystemStatus, api } from '../lib/api'
import { isStaff, useAuth } from '../lib/auth'
import { useLive } from '../lib/live'
import { relative } from '../lib/time'
import { Dot } from './ui'
import { visibleInterval } from '../lib/visibleInterval'

type Tone = 'ok' | 'bad' | 'idle' | 'warn'

/** Everyday names for the boards whose registered name is a code. */
const PLAIN: [RegExp, string][] = [
  [/^BIN_NODE/i, 'Consumables bin'], [/^REUSE_BIN/i, 'Reusables bin'],
  [/^ADMIN-LAPTOP/i, 'Admin laptop'], [/^Door Controller/i, 'Door'], [/^Entry Camera/i, 'Door camera'], [/ - ENGINEER PC$/i, ' (engineer)'],
]
function plain(name: string): string {
  for (const [re, label] of PLAIN) {
    if (!re.test(name)) continue
    if (!label.startsWith(' ')) return label
    const who = name.replace(re, '')
    return who.charAt(0) + who.slice(1).toLowerCase() + label
  }
  return name.replace(/ \(physical\)$/i, '')
}

const GROUPS: { label: string; icon: LucideIcon; match: RegExp }[] = [
  { label: 'Lab boards', icon: CircuitBoard, match: /NODE|BIN|ESP32|Controller/i },
  { label: 'Robots', icon: Bot, match: /UR5|FANUC|robot/i },
  { label: 'Cameras', icon: Camera, match: /camera/i },
  { label: 'Computers', icon: Monitor, match: /^PC|\bPC\b|LAPTOP/i },
  { label: 'Other', icon: PlugZap, match: /./ },
]
/** Each offline device once, under the first group it fits; the same name twice becomes "name x2". */
function grouped(names: string[]) {
  const out = GROUPS.map(g => ({ ...g, total: 0, names: new Map<string, number>() }))
  for (const n of names) {
    const g = out.find(x => x.match.test(n))!
    g.total++
    g.names.set(plain(n), (g.names.get(plain(n)) ?? 0) + 1)
  }
  return out.filter(g => g.total > 0)
}

export default function SystemHealth() {
  const { user } = useAuth()
  const { connected } = useLive()
  const [s, setS] = useState<SystemStatus | null>(null)
  const [apiUp, setApiUp] = useState<boolean | null>(null)
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const load = () => api.systemStatus()
      .then(r => { setS(r); setApiUp(true) })
      .catch(() => setApiUp(false))
    load()
    const t = visibleInterval(load, 30000)
    return () => window.clearInterval(t)
  }, [])

  useEffect(() => {
    if (!open) return
    const h = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', h)
    return () => document.removeEventListener('mousedown', h)
  }, [open])

  const healthy = apiUp === true && s?.database === true
  // "Healthy" only when the controllers are up too: a working portal with the
  // door / sensors offline is not a healthy lab (audit 2026-10-12).
  const devicesOff = s?.offline_devices?.length ?? 0
  const off = `${devicesOff} device${devicesOff === 1 ? '' : 's'} not connected`
  const label = apiUp === null ? 'Checking...'
    : healthy ? (devicesOff ? off : 'All working')
    : apiUp === false ? 'Portal not answering' : 'Portal has a problem'
  const title = apiUp === null ? 'Checking the portal...'
    : healthy ? 'The portal is working' : apiUp === false ? 'The portal is not answering' : 'The portal has a problem'
  const sub = apiUp === null ? 'One moment.'
    : healthy ? (devicesOff ? off : 'Every lab device is connected.')
    : 'Some pages may not load. Tell the lab staff if it stays like this.'
  const tone = apiUp === null ? 'idle' : healthy ? (devicesOff ? 'warn' : 'ok') : 'bad'

  const rows: { name: string; tone: Tone; value: string }[] = [
    { name: 'Portal', tone: apiUp === null ? 'idle' : apiUp ? 'ok' : 'bad',
      value: apiUp === null ? 'Checking' : apiUp ? 'Working' : 'Not answering' },
    { name: 'Saved data', tone: !s ? 'idle' : s.database ? 'ok' : 'bad',
      value: !s ? 'Unknown' : s.database ? 'Working' : 'Not working' },
    { name: 'Live updates', tone: connected ? 'ok' : 'warn', value: connected ? 'On' : 'Reconnecting' },
    {
      name: 'Doors',
      tone: !s || s.controllers_total === 0 ? 'idle'
        : s.controllers_online === s.controllers_total ? 'ok'
        : s.devices_reporting === 0 ? 'idle' : 'warn',
      value: !s ? 'Unknown' : s.controllers_total === 0 ? 'None set up'
        : `${s.controllers_online} of ${s.controllers_total} connected`,
    },
    // Optional: the lab runs offline. Never counted against "healthy".
    { name: 'Internet', tone: s?.internet ? 'ok' : 'idle',
      value: !s || s.internet == null ? 'Unknown' : s.internet ? 'Connected' : 'Off (not needed)' },
  ]
  const groups = grouped(s?.offline_devices ?? [])
  const HeadIcon = tone === 'ok' ? CheckCircle2 : tone === 'idle' ? Activity : TriangleAlert
  const head = { ok: 'bg-emerald-400/10 text-emerald-300', warn: 'bg-amber-400/10 text-amber-300',
                 bad: 'bg-rose-400/10 text-rose-300', idle: 'bg-white/5 text-slate-300' }[tone as Tone]

  return (
    <div className="relative" ref={ref}>
      <button type="button" onClick={() => setOpen(o => !o)} aria-expanded={open} aria-label={`Lab status: ${label}`}
        className="glass-control flex items-center gap-2 px-3 text-[12.5px] whitespace-nowrap">
        <Dot tone={tone} live={healthy} />
        <span className="hidden md:inline">{label}</span>
        <Activity size={14} className="md:hidden text-slate-300" />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }} transition={{ duration: .14 }}
            className="card pop z-40 overflow-hidden max-sm:fixed max-sm:inset-x-3 max-sm:top-16
                       sm:absolute sm:right-0 sm:mt-2 sm:w-[340px]">
            <div className="max-h-[calc(100vh-6rem)] overflow-y-auto p-4">
              <div className="flex items-center gap-3">
                <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${head}`}><HeadIcon size={20} /></span>
                <div className="min-w-0">
                  <div className="text-[15px] font-semibold leading-tight text-white">{title}</div>
                  <div className="mt-0.5 text-[12.5px] text-slate-300">{sub}</div>
                </div>
              </div>

              {groups.length > 0 && (
                <ul className="mt-4 space-y-3" aria-label="Devices not connected">
                  {groups.map(g => (
                    <li key={g.label}>
                      <div className="flex items-center gap-2 text-[13px] text-slate-200">
                        <g.icon size={15} className="text-amber-300" />
                        <span className="font-medium">{g.label}</span>
                        <span className="ml-auto tabular-nums text-slate-400">{g.total}</span>
                      </div>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {[...g.names].map(([n, count]) => (
                          <span key={n} className="rounded-md border border-white/10 bg-white/5 px-2 py-0.5 text-[12px] text-slate-200">
                            {n}{count > 1 ? ` x${count}` : ''}
                          </span>
                        ))}
                      </div>
                    </li>
                  ))}
                </ul>
              )}

              <dl className="mt-4 space-y-2 border-t border-white/10 pt-3">
                {rows.map(r => (
                  <div key={r.name} className="flex items-center justify-between text-[13px]">
                    <dt className="text-slate-300">{r.name}</dt>
                    <dd className="flex items-center gap-2 text-slate-100"><Dot tone={r.tone} />{r.value}</dd>
                  </div>
                ))}
              </dl>

              <div className="mt-3 flex items-center justify-between gap-3 border-t border-white/10 pt-3 text-[12px] text-slate-400">
                <span>{s?.last_heartbeat_at ? `Last device signal: ${relative(s.last_heartbeat_at)}` : 'No device has sent a signal yet'}</span>
                {isStaff(user) && (
                  <Link to="/admin/equipment" onClick={() => setOpen(false)}
                    className="link inline-flex shrink-0 items-center gap-1">See devices <ArrowRight size={13} /></Link>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
