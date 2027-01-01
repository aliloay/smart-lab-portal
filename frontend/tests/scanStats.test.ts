// Measured values of the phone scan (2026-12-30).
import test from 'node:test'
import assert from 'node:assert/strict'
import { ScanStats, percentile } from '../src/lib/scanStats'

test('percentiles are real values of the list', () => {
  assert.equal(percentile([], 50), null)
  assert.equal(percentile([7], 95), 7)
  assert.equal(percentile([5, 1, 3], 50), 3)
  assert.equal(percentile(Array.from({ length: 100 }, (_, i) => i + 1), 95), 95)
})

test('times and counts of one camera session, the newest 300 only', () => {
  const s = new ScanStats()
  s.decoder = 'program (jsQR)'
  for (let i = 1; i <= 400; i++) s.add('decode', i)
  s.add('decode', -5); s.add('decode', Number.NaN)                 // a clock step is not a measurement
  s.count('decoded', 400); s.count('peopleSent')
  const r = s.read()
  assert.deepEqual(r.ms.decode, { p50: 250, p95: 385, n: 300 })
  assert.equal(r.ms.people, undefined)
  assert.equal(r.counts.decoded, 400)
  s.clear()
  assert.deepEqual(s.read().ms, {})
})
