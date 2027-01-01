/**
 * What stands below the first sentences of an answer (2026-12-29), the same in the chat and on the phone scan:
 * the lines that help, up to three questions to tap when the assistant was not sure (30 Dec 2026), one sentence about what the answer cannot promise, one question that fits next, and in the
 * last line where it comes from in plain words. No search steps, no file names (owner: "it should be simple word for the file"), and
 * no small print (owner, 30 Dec 2026): every line can be read without effort.
 */
import { ReactNode } from 'react'
import { CornerDownRight } from 'lucide-react'
import { AnswerParts, sourceNames } from '../lib/answer'

export default function AnswerExtras({ a, onAsk, busy }: { a: AnswerParts; onAsk?: (q: string) => void; busy?: boolean }) {
  const maybe = onAsk ? a.suggestions ?? [] : []
  if (!a.details?.length && !a.limitations?.length && !maybe.length && !(a.suggested_followup && onAsk)) return null
  return (
    <div className="mt-1.5 space-y-1.5">
      {!!a.details?.length && (
        <ul className="list-disc pl-5 space-y-1 text-[14px] leading-relaxed text-slate-200">
          {a.details.map((d, i) => <li key={i}>{d}</li>)}</ul>)}
      {!!a.limitations?.length && <p className="text-[13.5px] leading-relaxed text-slate-400">{a.limitations.join(' ')}</p>}
      {maybe.length > 0 && (
        <div className="space-y-1.5">
          {a.route !== 'CLARIFY' && <p className="text-[14px] text-slate-300">Did you mean:</p>}
          <div className="flex flex-wrap gap-2">
            {maybe.map(q => (
              <button key={q} type="button" disabled={busy} onClick={() => onAsk!(q)}
                      className="text-left text-[13.5px] px-3 py-1.5 rounded-lg border border-ink-600 bg-ink-800/50 text-slate-200
                                 hover:text-white hover:border-accent-400/50 disabled:opacity-60">{q}</button>))}
          </div>
        </div>)}
      {a.suggested_followup && onAsk && (
        <button type="button" disabled={busy} onClick={() => onAsk(a.suggested_followup!)}
                className="inline-flex items-center gap-1 text-left text-[13.5px] text-accent-300 hover:text-accent-200 disabled:opacity-60">
          <CornerDownRight size={13} className="shrink-0" />{a.suggested_followup}</button>)}
    </div>)
}

/** The last line of an answer: its source, and what the page puts next to it (the two thumbs in the chat). */
export function AnswerFoot({ a, children }: { a: AnswerParts; children?: ReactNode }) {
  const src = sourceNames(a.sources)
  if (!src.length && !children) return null
  return (
    <div className="mt-2 flex items-end gap-3">
      <p className="flex-1 min-w-0 text-[13px] text-slate-400">{src.length > 0 && <>{src.length > 1 ? 'Sources' : 'Source'}: {src.join(', ')}</>}</p>
      {children}
    </div>)
}
