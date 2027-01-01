// What stands under an answer of the assistant (2026-12-29): the source in plain words and how old it is.
// Pure helpers (no React, no DOM): tests/answer.test.ts.

export interface AnswerSource { title: string; kind: string; date?: string | null }
export interface Freshness { state: 'current' | 'stale' | 'historical' | 'unknown'; as_of: string | null }
/** The parts of an answer next to its first sentences. Older answers have none of them. */
export interface AnswerParts {
  details?: string[]; limitations?: string[]; sources?: AnswerSource[]; freshness?: Freshness
  confidence?: 'high' | 'medium' | 'low'; suggested_followup?: string | null; suggestions?: string[]; route?: string; intent?: string
}

const FILE = /[\\/]|\.(?:py|md|tsx?|ino|json|ya?ml)\b/i
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

const day = (d: Date) => `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`
const clock = (d: Date) => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`

/** "Device status (21:35)", "Camera identity test (6 Dec 2026)", "Door authentication procedure": at most three.
 *  Sources of the same moment show it once, behind the last of them: "Alerts, Device status (21:35)". */
export function sourceNames(sources: AnswerSource[] | undefined, now = new Date()): string[] {
  const out: { name: string; note: string }[] = []
  for (const s of sources ?? []) {
    if (!s.title) continue
    const name = FILE.test(s.title) ? 'Project documents' : s.title        // a file name never reaches the page
    const d = s.date ? new Date(s.date) : null
    let note = ''
    if (d && !Number.isNaN(d.getTime())) {
      if (s.kind === 'live_record') note = day(d) === day(now) ? clock(d) : day(d)
      else if (s.kind === 'tested' || s.kind === 'historical') note = day(d)
    }
    if (!out.some(o => o.name === name && o.note === note)) out.push({ name, note })
  }
  const top = out.slice(0, 3)
  return top.map((o, i) => o.note && o.note !== top[i + 1]?.note ? `${o.name} (${o.note})` : o.name)
}

/** What the voice says: the first sentences; the steps too when the answer is a list ("Do this step by step:"). */
export function spokenText(a: { answer: string; details?: string[] }): string {
  return a.answer.trim().endsWith(':') && a.details?.length
    ? `${a.answer.trim()} ${a.details.map(d => d.replace(/^\d+\.\s*/, '').replace(/[.;]?$/, '.')).join(' ')}` : a.answer
}

/** A streamed answer, line by line: text while it is written, then one complete answer. */
export interface StreamState<T> { text: string; final: T | null; error: string | null; writing?: boolean; busy?: string | null }
export const freshStream = <T,>(): StreamState<T> => ({ text: '', final: null, error: null })

/** What the page says while an answer is written. Live vision has the graphics card, so the answer takes longer: say so. */
export const waitText = (busy?: string | null): string =>
  busy === 'cameras' ? 'Writing the answer. This can take up to a minute while the cameras are working…'
    : busy === 'scan' ? 'Writing the answer. This can take up to a minute during a phone scan…' : 'Looking it up…'

/** Folds one line into the answer. A blank or broken line is skipped; unknown events (progress of older servers) too. */
export function foldLine<T>(s: StreamState<T>, line: string): StreamState<T> {
  let e: { type?: string; text?: string; detail?: string; writing?: boolean; busy?: string | null } | null = null
  try { e = JSON.parse(line) } catch { return s }
  if (!e || typeof e !== 'object' || Array.isArray(e)) return s
  if (e.type === 'meta') return { ...s, writing: !!e.writing, busy: e.busy ?? null }
  if (e.type === 'token' && e.text) return { ...s, text: s.text + e.text }
  if (e.type === 'error') return { ...s, error: e.detail || 'The assistant could not answer.' }
  if (e.type === 'final') return { ...s, final: e as unknown as T }
  return s
}
