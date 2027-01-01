/**
 * Measured values of the phone scan (2026-12-30): how often a picture is checked, how long an answer takes and how old
 * the frame on the screen is. Kept in memory for this camera session only, shown to administrators and read by the
 * phone-scan test (frontend/e2e/scan_measure.mjs). No picture and no name is kept here.
 */
export type Measure = 'decode' | 'people' | 'peopleRtt' | 'lookRtt' | 'face' | 'peopleAge' | 'lookAge' | 'markerAge'
export type Count = 'decoded' | 'peopleSent' | 'peopleReused' | 'peopleFailed' | 'lookSent' | 'lookFailed'

const KEEP = 300                                    // values per measure: about the last minutes

export function percentile(values: number[], p: number): number | null {
  if (!values.length) return null
  const v = [...values].sort((a, b) => a - b)
  return v[Math.min(v.length - 1, Math.max(0, Math.ceil(p / 100 * v.length) - 1))]
}

export class ScanStats {
  private values = new Map<Measure, number[]>()
  private counts = new Map<Count, number>()
  private from = performance.now()
  decoder = ''

  clear() { this.values.clear(); this.counts.clear(); this.from = performance.now() }

  add(m: Measure, ms: number) {
    if (!Number.isFinite(ms) || ms < 0) return
    const v = this.values.get(m) ?? []
    v.push(ms)
    if (v.length > KEEP) v.shift()
    this.values.set(m, v)
  }

  count(c: Count, n = 1) { this.counts.set(c, (this.counts.get(c) ?? 0) + n) }

  /** Everything in one object: seconds since the start, rates per second, p50 and p95 in milliseconds. */
  read() {
    const seconds = Math.max(0.001, (performance.now() - this.from) / 1000)
    const n = (c: Count) => this.counts.get(c) ?? 0
    const ms: Partial<Record<Measure, { p50: number; p95: number; n: number }>> = {}
    for (const [m, v] of this.values) if (v.length) ms[m] = { p50: Math.round(percentile(v, 50)!), p95: Math.round(percentile(v, 95)!), n: v.length }
    return {
      seconds: Math.round(seconds), decoder: this.decoder, ms, counts: Object.fromEntries(this.counts) as Partial<Record<Count, number>>,
      perSecond: { markers: +(n('decoded') / seconds).toFixed(1),
                   people: +(n('peopleSent') / seconds).toFixed(2), look: +(n('lookSent') / seconds).toFixed(2) },
    }
  }
}
