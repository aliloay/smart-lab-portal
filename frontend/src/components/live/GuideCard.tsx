/**
 * What a thing is, what it does, where it is and how to use it (2026-12-29) - the device guide in a few plain lines.
 * After a marker scan it stands under the live values; for something recognised by its look only it stands alone and
 * says so: a kind of thing has no place, no state and no number.
 */
import { ScanGuide } from '../../lib/api'
import { Chip } from '../ui'

const dot = (s: string) => /[.!?]$/.test(s) ? s : `${s}.`

export function GuideLines({ g }: { g: ScanGuide }) {
  return (
    <dl className="text-[14px] leading-relaxed space-y-1">
      <div><dt className="sr-only">What it is</dt><dd className="text-slate-200">{dot(g.what)}{g.does ? ` ${g.does}` : ''}</dd></div>
      {g.place && <div><dt className="inline text-slate-400">Where: </dt><dd className="inline text-slate-200">{g.place}</dd></div>}
      {g.use && <div><dt className="inline text-slate-400">How to use it: </dt><dd className="inline text-slate-200">{g.use}</dd></div>}
      {g.safety && <div><dt className="inline text-warn-soft">Safety: </dt><dd className="inline text-slate-200">{g.safety}</dd></div>}
    </dl>)
}

/** Recognised by its look: sure enough to explain it, never enough to say which one it is. */
export default function LookCard({ g, sure }: { g: ScanGuide; sure: boolean }) {
  return (
    <div className="card p-3.5 space-y-1.5">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-[15px] font-semibold text-white">{sure ? 'Looks like' : 'Might be'}: {g.name}</span>
        <span className="ml-auto"><Chip tone="idle">by its look</Chip></span>
      </div>
      <GuideLines g={g} />
      <p className="text-[13.5px] text-slate-400">Scan its marker to be sure and to see its live values.</p>
    </div>)
}
