import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  Activity, DoorOpen, Download, Filter, ListChecks, PlayCircle, ShieldCheck, Wrench, X,
} from 'lucide-react'
import { AccessEvent, Lab, Session, User, api, fetchBlob } from '../lib/api'
import { isAdmin, useAuth } from '../lib/auth'
import { useLive, useLiveMessages } from '../lib/live'
import {
  DOOR_EVENTS, denialShort, denialText, endReasonText, eventLabel, eventTone, methodLabel,
} from '../lib/labels'
import { fmtDate, fmtDuration, fmtTimeSec, relative } from '../lib/time'
import { exportExcel, exportPdf } from '../lib/exportTable'
import {
  Chip, Dot, Drawer, EmptyState, ErrorBanner, KV, PageHeader, Select, Skeleton, Tabs,
} from '../components/ui'

/** Outcome shortcuts, mapped onto the real filters the API understands. */
const OUTCOMES: { key: string; label: string; q: Record<string, string | string[]> }[] = [
  { key: 'all', label: 'All events', q: {} },
  { key: 'granted', label: 'Granted', q: { event_type: ['ACCESS_GRANTED'] } },
  { key: 'denied', label: 'Denied', q: { event_type: ['ACCESS_DENIED'] } },
  { key: 'security', label: 'All security events', q: { security_only: 'true' } },
  { key: 'mismatch', label: 'Identity mismatch', q: { reason: 'IDENTITY_MISMATCH' } },
  { key: 'expired', label: 'Expired QR', q: { reason: 'BOOKING_EXPIRED' } },
  { key: 'wronglab', label: 'Wrong lab', q: { reason: 'WRONG_LAB' } },
  { key: 'rfid', label: 'Unknown RFID', q: { reason: 'UNKNOWN_CREDENTIAL' } },
  { key: 'bio', label: 'Biometric failed', q: { reason: 'BIOMETRIC_FAILED' } },
  { key: 'door', label: 'Door', q: { event_type: ['DOOR_OPENED', 'DOOR_CLOSED', 'EXIT_RECORDED'] } },
]

const EVENT_TYPES = [
  'QR_SCAN', 'QR_VALIDATED', 'QR_REJECTED', 'RFID_ACCEPTED', 'RFID_REJECTED',
  'FINGERPRINT_ACCEPTED', 'FINGERPRINT_REJECTED', 'FACE_ACCEPTED', 'FACE_REJECTED',
  'IDENTITY_MISMATCH', 'ACCESS_GRANTED', 'ACCESS_DENIED', 'DOOR_OPENED', 'DOOR_CLOSED',
  'EXIT_RECORDED', 'BOOKING_CREATED', 'BOOKING_CONFIRMED', 'BOOKING_CANCELLED',
  'QR_GENERATED', 'DEVICE_ONLINE', 'DEVICE_OFFLINE', 'ASSET_CHECKOUT', 'ASSET_RETURN',
]

export default function AccessMonitor() {
  const { user } = useAuth()
  const [tab, setTab] = useState<'events' | 'sessions'>('events')
  return (
    <div>
      <PageHeader eyebrow="Security & traceability" title={isAdmin(user) ? 'Access & audit' : 'Entry log'}
        sub="Every authentication attempt and door transition, with the reason it was allowed or refused - and every occupancy session."
        actions={<Link to="/demo" className="btn-ghost"><PlayCircle size={16} />Simulation mode</Link>} />
      {/* 2026-12-17 (owner): lab staff see the Entry log only; Lab events (the full audit) is for administrators */}
      {isAdmin(user) ? <>
      <Tabs id="access" value={tab} onChange={setTab} tabs={[
        { key: 'events', label: 'Lab events', icon: <Activity size={14} /> },
        { key: 'sessions', label: 'Entry log', icon: <DoorOpen size={14} /> },
      ]} />
      <div className="mt-5">{tab === 'events' ? <Events /> : <Sessions />}</div></> : <div className="mt-5"><Sessions /></div>}
    </div>
  )
}

function Events() {
  const nav = useNavigate()
  const { connected } = useLive()
  const [lookingUp, setLookingUp] = useState(false)

  // Any door event of an identified person belongs to a visit: find it.
  async function openSession(e: AccessEvent) {
    if (!e.user_id || !e.lab_id) return
    setLookingUp(true)
    try {
      const r = await api.sessionLookup(e.user_id, e.lab_id, e.created_at)
      if (r.session_id) nav(`/sessions/${r.session_id}`)
      else setError('No access session was opened around this event - access was not granted.')
    } catch (err) { setError(err instanceof Error ? err.message : 'Lookup failed') }
    finally { setLookingUp(false); setSelected(null) }
  }
  const [rows, setRows] = useState<AccessEvent[] | null>(null)
  // Drawing all 400 rows froze the page ~0.5 s on open (2026-10-19); the newest 80 come first.
  const [shown, setShown] = useState(80)
  const [labs, setLabs] = useState<Lab[]>([])
  const [users, setUsers] = useState<User[]>([])
  const [outcome, setOutcome] = useState('all')
  const [f, setF] = useState({ lab_id: [] as string[], user_id: [] as string[], event_type: [] as string[], method: [] as string[], since: '', until: '' })
  const [selected, setSelected] = useState<AccessEvent | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.labs().then(setLabs).catch(() => {})
    api.users().then(setUsers).catch(() => {})
  }, [])

  const query = useMemo(() => {
    const q: Record<string, string | string[] | number | undefined> = { limit: 400,
      lab_id: f.lab_id.length ? f.lab_id : undefined, user_id: f.user_id.length ? f.user_id : undefined,
      method: f.method.length ? f.method : undefined,
      since: f.since ? new Date(`${f.since}T00:00`).toISOString() : undefined,
      until: f.until ? new Date(`${f.until}T23:59:59`).toISOString() : undefined }
    const o = OUTCOMES.find(x => x.key === outcome)!.q
    Object.assign(q, o)
    if (f.event_type.length) q.event_type = f.event_type      // picked events win over the quick chip
    return q
  }, [f, outcome])

  const load = useCallback(() => {
    api.events(query as Record<string, string>).then(setRows)
      .catch(e => { setError(e.message); setRows([]) })
  }, [query])
  useEffect(() => { setRows(null); load() }, [load])

  const reload = useRef<number>()
  const unfiltered = outcome === 'all' && !Object.values(f).some(v => Array.isArray(v) ? v.length : v)
  useLiveMessages(m => {
    if (m.type !== 'access_event') return
    if (unfiltered) setRows(p => [m.event, ...(p ?? []).filter(x => x.id !== m.event.id)].slice(0, 400))
    else { window.clearTimeout(reload.current); reload.current = window.setTimeout(load, 2000) }
  })
  useEffect(() => () => window.clearTimeout(reload.current), [])

  async function exportCsv() {
    try {
      const blob = await fetchBlob(api.exportEventsPath(f.lab_id.length === 1 ? Number(f.lab_id[0]) : undefined))
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `access-events-${new Date().toISOString().slice(0, 10)}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) { setError(e instanceof Error ? e.message : 'Export failed') }
  }

  const range = f.since || f.until ? `${f.since || 'start'} to ${f.until || 'today'}` : 'latest 400 events'
  const eventTable = (): [string[], (string | null)[][]] => [['Date', 'Time', 'Lab', 'Event', 'Person', 'Method', 'Reason', 'Detail'],
    (rows ?? []).map(e => [fmtDate(e.created_at), fmtTimeSec(e.created_at), e.lab_code ?? '', eventLabel(e.event_type),
      e.user_name ?? 'Not identified', e.method ? methodLabel(e.method) : '', e.reason ? denialShort(e.reason) : '', e.message ?? ''])]
  function exportEvents(kind: 'xls' | 'pdf') {
    try {
      const [h, r] = eventTable()
      if (kind === 'xls') exportExcel(`lab-events-${f.since || 'latest'}-${f.until || new Date().toISOString().slice(0, 10)}`, 'Lab events', h, r)
      else exportPdf('Lab events', `${range} · ${r.length} rows · exported ${new Date().toLocaleString()}`, h, r)
    } catch (e) { setError(e instanceof Error ? e.message : 'Export failed') }
  }

  const set = (k: 'since' | 'until') => (v: string) => setF(p => ({ ...p, [k]: v }))
  const setMany = (k: 'lab_id' | 'user_id' | 'event_type' | 'method') => (v: string[]) => setF(p => ({ ...p, [k]: v }))
  const active = Object.values(f).filter(v => Array.isArray(v) ? v.length : v).length + (outcome !== 'all' ? 1 : 0)

  return (
    <div>
      {error && <div className="mb-4"><ErrorBanner message={error} onDismiss={() => setError('')} /></div>}
      <div className="flex gap-2 overflow-x-auto no-scrollbar pb-1 mb-3">
        {OUTCOMES.map(o => (
          <button key={o.key} onClick={() => setOutcome(o.key)} aria-pressed={outcome === o.key}
            className={`btn btn-sm border shrink-0 ${outcome === o.key
              ? 'bg-accent-500/15 text-accent-100 border-accent-500/45'
              : 'border-ink-500 text-slate-300 hover:text-white bg-ink-800/40'}`}>{o.label}</button>
        ))}
      </div>
      <div className="card p-4 mb-4">
        <div className="flex items-center gap-2 mb-3">
          <Filter size={13} className="text-slate-400" /><span className="label">Filters</span>
          {active > 0 && <button className="text-xs link inline-flex items-center gap-1"
            onClick={() => { setF({ lab_id: [] as string[], user_id: [] as string[], event_type: [] as string[], method: [] as string[], since: '', until: '' }); setOutcome('all') }}>
            <X size={12} />Clear {active}</button>}
          <span className="ml-auto flex items-center gap-3">
            <span className="flex items-center gap-1.5 text-[12px] text-slate-400">
              <Dot tone={connected ? 'ok' : 'idle'} live={connected} />{connected ? 'Live' : 'Reconnecting'}</span>
            <button onClick={() => exportEvents('xls')} className="btn-ghost btn-sm" disabled={!rows?.length}><Download size={14} />Excel</button>
            <button onClick={() => exportEvents('pdf')} className="btn-ghost btn-sm" disabled={!rows?.length}><Download size={14} />PDF</button>
            <button onClick={exportCsv} className="btn-ghost btn-sm"><Download size={14} />CSV</button>
          </span>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-6 gap-3">
          <MultiSelect all="All labs" value={f.lab_id} onChange={setMany('lab_id')}
                  options={[['', 'All labs'], ...labs.map(l => [String(l.id), l.code] as [string, string])]} />
          <MultiSelect all="Anyone" value={f.user_id} onChange={setMany('user_id')}
                  options={[['', 'Anyone'], ...users.map(u => [String(u.id), u.full_name] as [string, string])]} />
          <MultiSelect all="Any event" value={f.event_type} onChange={setMany('event_type')}
                  options={[['', 'Any event'], ...EVENT_TYPES.map(t => [t, eventLabel(t)] as [string, string])]} />
          <MultiSelect all="Any method" value={f.method} onChange={setMany('method')}
                  options={[['', 'Any method'], ...['QR', 'RFID', 'FINGERPRINT', 'FACE', 'PORTAL']
                    .map(m => [m, methodLabel(m)] as [string, string])]} />
          <input type="date" className="input" value={f.since} onChange={e => set('since')(e.target.value)} aria-label="From" />
          <input type="date" className="input" value={f.until} onChange={e => set('until')(e.target.value)} aria-label="To" />
        </div>
      </div>

      <div className="card overflow-hidden">
        {rows === null ? <div className="p-4 space-y-2">{[0, 1, 2, 3, 4].map(i => <Skeleton key={i} className="h-10" />)}</div>
          : rows.length === 0 ? <EmptyState icon={<ShieldCheck size={20} />} title="No events match"
              detail="Widen the filters, or wait for activity at a door." />
          : (
            <div className="overflow-x-auto max-h-[64vh]">
              <table className="w-full min-w-[980px]">
                <thead><tr>
                  <th className="th">Time</th><th className="th">Lab</th><th className="th">Event</th>
                  <th className="th">Person</th><th className="th">Method</th><th className="th">Reason</th>
                  <th className="th">Detail</th><th className="th"></th>
                </tr></thead>
                <tbody>
                  {rows.slice(0, shown).map(e => (
                    <tr key={e.id} className="tr cursor-pointer" onClick={() => setSelected(e)}>
                      <td className="td whitespace-nowrap text-slate-300 tnum">
                        <div>{fmtTimeSec(e.created_at)}</div>
                        <div className="text-[11px] text-slate-500">{fmtDate(e.created_at)}</div>
                      </td>
                      <td className="td mono text-slate-300">{e.lab_code ?? '—'}</td>
                      <td className="td"><Chip tone={eventTone(e.event_type)}>{eventLabel(e.event_type)}</Chip></td>
                      <td className="td text-slate-100">{e.user_name ?? <span className="text-slate-500">Not identified</span>}</td>
                      <td className="td text-slate-300">{e.method ? methodLabel(e.method) : '—'}</td>
                      <td className="td">{e.reason ? <span className="text-bad-soft text-[12.5px]">{denialShort(e.reason)}</span>
                        : <span className="text-slate-600">—</span>}</td>
                      <td className="td text-slate-400 max-w-[280px] truncate">{e.message}</td>
                      <td className="td text-right">{e.booking_id && (
                        <Link to={`/bookings/${e.booking_id}`} onClick={ev => ev.stopPropagation()}
                              className="text-xs link whitespace-nowrap">Trace</Link>)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {rows.length > shown && (
                <div className="p-3 text-center">
                  <button className="btn-ghost btn-sm" onClick={() => setShown(s => s + 200)}>
                    Show more ({rows.length - shown} older)</button>
                </div>)}
            </div>
          )}
      </div>

      <Drawer open={!!selected} onClose={() => setSelected(null)}
              title={selected ? eventLabel(selected.event_type) : ''}
              subtitle={selected ? `Access event #${selected.id} · ${relative(selected.created_at)}` : ''}>
        {selected && (
          <div className="space-y-5">
            <Chip tone={eventTone(selected.event_type)}>{selected.event_type.replace(/_/g, ' ')}</Chip>
            {selected.reason && (
              <div className="rounded-xl border border-bad/40 bg-bad/[0.08] p-4">
                <div className="label !text-bad-soft/80">Why it was refused</div>
                <div className="mt-1.5 text-sm text-red-100">{denialText(selected.reason)}</div>
                <div className="mono text-bad-soft/70 mt-1">{selected.reason}</div>
              </div>
            )}
            <dl>
              <KV label="Timestamp">{new Date(selected.created_at).toLocaleString([], { hour12: false })}</KV>
              <KV label="Laboratory" mono>{selected.lab_code ?? '—'}</KV>
              <KV label="Person">{selected.user_name ?? 'Not identified'}</KV>
              <KV label="Method">{selected.method ? methodLabel(selected.method) : '—'}</KV>
              <KV label="Result">{selected.result ?? '—'}</KV>
              <KV label="Booking" mono>{selected.booking_id ? `#${selected.booking_id}` : '—'}</KV>
              <KV label="Device">{selected.device_name ?? (selected.device_id ? `#${selected.device_id}` : '—')}</KV>
            </dl>
            <div><div className="label mb-1.5">Message</div>
              <p className="text-[13.5px] text-slate-200 leading-relaxed">{selected.message || '—'}</p></div>
            <div className="flex flex-col gap-2">
              {selected.user_id && selected.lab_id && DOOR_EVENTS.has(selected.event_type) && (
                <button className="btn-primary" disabled={lookingUp} onClick={() => openSession(selected)}>
                  <DoorOpen size={15} />{lookingUp ? 'Finding the session…' : 'Open the access session'}</button>
              )}
              {selected.booking_id && (
                <Link to={`/bookings/${selected.booking_id}`} className="btn-ghost"><ListChecks size={15} />
                  Open the full booking trace</Link>
              )}
              {selected.lab_id && (
                <Link to={`/issues/new?lab=${selected.lab_id}&event=${selected.id}${selected.device_id ? `&device=${selected.device_id}` : ''}`}
                      className="btn-ghost"><Wrench size={15} />Report a hardware issue from this event</Link>
              )}
            </div>
          </div>
        )}
      </Drawer>
    </div>
  )
}

function Sessions() {
  const [rows, setRows] = useState<Session[] | null>(null)
  const [openOnly, setOpenOnly] = useState(false)
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [err, setErr] = useState('')
  // Same as Events: drawing every session at once froze the tab on open (owner, 2026-10-20); newest 60 first.
  const [shown, setShown] = useState(60)
  const load = useCallback(() => api.sessions({ open_only: openOnly || undefined, limit: 1000 })
    .then(setRows).catch(() => setRows([])), [openOnly])
  useEffect(() => { setRows(null); load() }, [load])
  useLiveMessages(m => {
    if (m.type === 'access_event' && /^(ACCESS_GRANTED|DOOR|EXIT)/.test(m.event.event_type)) load()
  })

  const inRange = (rows ?? []).filter(s => {
    const d = new Date(s.started_at)
    return (!from || d >= new Date(`${from}T00:00`)) && (!to || d <= new Date(`${to}T23:59:59`))
  })
  function exportSessions(kind: 'xls' | 'pdf') {
    const h = ['Date', 'Entry', 'Lab', 'Person', 'Factors', 'Door opened', 'Door closed', 'Exit / end', 'Inside']
    const r = inRange.map(s => [fmtDate(s.started_at), fmtTimeSec(s.started_at), s.lab_code, s.user_name,
      methodLabel(s.entry_method) + (s.second_factor ? ` + ${methodLabel(s.second_factor)}` : ''),
      s.door_opened_at ? fmtTimeSec(s.door_opened_at) : '', s.door_closed_at ? fmtTimeSec(s.door_closed_at) : '',
      s.ended_at === null ? 'Inside now' : s.end_reason === 'EXIT_RECORDED' ? `Exit ${fmtTimeSec(s.ended_at)}` : endReasonText(s.end_reason),
      s.duration_minutes != null ? fmtDuration(s.duration_minutes) : ''])
    const span = from || to ? `${from || 'start'} to ${to || 'today'}` : 'all loaded entries'
    try {
      if (kind === 'xls') exportExcel(`entry-log-${from || 'all'}-${to || new Date().toISOString().slice(0, 10)}`, 'Entry log', h, r)
      else exportPdf('Entry log', `${span} · ${r.length} entries · exported ${new Date().toLocaleString()}`, h, r)
    } catch (e) { setErr(e instanceof Error ? e.message : 'Export failed') }
  }

  return (
    <div>
      {err && <div className="mb-3"><ErrorBanner message={err} onDismiss={() => setErr('')} /></div>}
      <div className="card p-3 mb-3 flex items-center gap-3 flex-wrap">
        <span className="label">From</span>
        <input type="date" className="input !w-auto" value={from} onChange={e => setFrom(e.target.value)} aria-label="From" />
        <span className="label">To</span>
        <input type="date" className="input !w-auto" value={to} onChange={e => setTo(e.target.value)} aria-label="To" />
        <span className="text-[12px] text-slate-400">{inRange.length} entries</span>
        <span className="ml-auto flex gap-2">
          <button className="btn-ghost btn-sm" disabled={!inRange.length} onClick={() => exportSessions('xls')}><Download size={14} />Excel</button>
          <button className="btn-ghost btn-sm" disabled={!inRange.length} onClick={() => exportSessions('pdf')}><Download size={14} />PDF</button>
        </span>
      </div>
      <div className="flex items-center justify-between gap-3 mb-3 flex-wrap">
        <p className="text-[13px] text-slate-400 max-w-2xl">
          A session opens when access is granted. The door closing behind someone does not end it;
          only a recorded exit gives an exit time and duration. Everything else says how the
          session actually stopped counting.
        </p>
        <label className="flex items-center gap-2 text-[13px] text-slate-300">
          <input type="checkbox" checked={openOnly} onChange={e => setOpenOnly(e.target.checked)}
                 className="accent-sky-500" />Inside now only</label>
      </div>
      <div className="card overflow-hidden">
        {rows === null ? <div className="p-4"><Skeleton className="h-40" /></div>
          : inRange.length === 0 ? <EmptyState icon={<DoorOpen size={20} />} title="No entries"
              detail="Sessions appear when the door grants access." />
          : (
            <div className="overflow-x-auto max-h-[64vh]">
              <table className="w-full min-w-[1000px]">
                <thead><tr>
                  <th className="th">Entry</th><th className="th">Lab</th><th className="th">Person</th>
                  <th className="th">Factors</th><th className="th">Door opened</th><th className="th">Door closed</th>
                  <th className="th">Exit / end</th><th className="th">Inside</th><th className="th"></th>
                </tr></thead>
                <tbody>
                  {inRange.slice(0, shown).map(s => (
                    <tr key={s.id} className="tr">
                      <td className="td tnum text-slate-200">{fmtTimeSec(s.started_at)}
                        <div className="text-[11px] text-slate-500">{fmtDate(s.started_at)}</div></td>
                      <td className="td mono text-slate-300">{s.lab_code}</td>
                      <td className="td text-slate-100">{s.user_name}</td>
                      <td className="td text-slate-300 text-[12.5px]">{methodLabel(s.entry_method)}
                        {s.second_factor ? ` + ${methodLabel(s.second_factor)}` : ''}</td>
                      <td className="td tnum text-slate-300">{s.door_opened_at ? fmtTimeSec(s.door_opened_at) : '—'}</td>
                      <td className="td tnum text-slate-300">{s.door_closed_at ? fmtTimeSec(s.door_closed_at) : '—'}</td>
                      <td className="td text-[12.5px]">
                        {s.ended_at === null ? <span className="flex items-center gap-1.5 text-violet-300"><Dot tone="violet" live />Inside</span>
                          : s.end_reason === 'EXIT_RECORDED' ? <span className="text-slate-100 tnum">Exit {fmtTimeSec(s.ended_at)}</span>
                          : <span className="text-slate-400">{endReasonText(s.end_reason)}</span>}
                      </td>
                      <td className="td tnum text-slate-200">{s.duration_minutes != null ? fmtDuration(s.duration_minutes) : '—'}</td>
                      <td className="td text-right whitespace-nowrap space-x-3">
                        <Link to={`/sessions/${s.id}`} className="text-xs link">Session</Link>
                        {s.booking_id && <Link to={`/bookings/${s.booking_id}`} className="text-xs text-slate-300 hover:text-white">Booking</Link>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {inRange.length > shown && (
                <div className="p-3 text-center">
                  <button className="btn-ghost btn-sm" onClick={() => setShown(n => n + 200)}>
                    Show more ({inRange.length - shown} older)</button>
                </div>)}
            </div>
          )}
      </div>
    </div>
  )
}


/** Several values per filter (owner 2026-12-17: "QR valid AND face rejected"): a checkbox list; none ticked = all. */
function MultiSelect({ all, value, onChange, options }: {
  all: string; value: string[]; onChange: (v: string[]) => void; options: [string, string][] }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const off = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', off)
    return () => document.removeEventListener('mousedown', off)
  }, [open])
  const opts = options.filter(([v]) => v !== '')
  const label = !value.length ? all : value.length === 1 ? (opts.find(o => o[0] === value[0])?.[1] ?? '1 selected') : `${value.length} selected`
  return (
    <div ref={box} className="relative">
      <button type="button" className="input w-full text-left flex items-center justify-between" aria-expanded={open}
              onClick={() => setOpen(o => !o)}>
        <span className={`truncate ${value.length ? 'text-white' : ''}`}>{label}</span><span className="text-slate-400 ml-2">▾</span></button>
      {open && <div className="absolute z-30 mt-1 w-full min-w-[220px] max-h-72 overflow-auto rounded-lg border border-ink-500 bg-ink-800 shadow-xl p-1">
        <button type="button" className="w-full text-left px-2 py-1.5 text-[13px] text-slate-300 hover:bg-white/5 rounded"
                onClick={() => onChange([])}>{all}</button>
        {opts.map(([v, l]) => (
          <label key={v} className="flex items-center gap-2 px-2 py-1.5 text-[13px] text-slate-100 hover:bg-white/5 rounded cursor-pointer">
            <input type="checkbox" className="accent-sky-500" checked={value.includes(v)}
                   onChange={e => onChange(e.target.checked ? [...value, v] : value.filter(x => x !== v))} />{l}</label>))}
      </div>}
    </div>
  )
}
