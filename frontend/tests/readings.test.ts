// Values of the environment node in everyday words (2026-12-30: the phone showed "flam 0state · humi 48%").
import test from 'node:test'
import assert from 'node:assert/strict'
import { inOrder, inWords, shortLine } from '../src/lib/readings'

const NODE = [{ metric: 'flame', value: 0, unit: 'state' }, { metric: 'humidity', value: 48, unit: '%' }, { metric: 'motion', value: 1, unit: 'state' },
  { metric: 'smoke', value: 0, unit: 'state' }, { metric: 'temperature', value: 24.63, unit: 'C' }]

test('numbers keep their unit, sensors say none or detected', () => {
  assert.deepEqual(NODE.map(r => { const w = inWords(r); return `${w.name}: ${w.text}` }),
    ['Flame: none', 'Humidity: 48 %', 'Motion: yes', 'Smoke or gas: none', 'Temperature: 24.6 °C'])
  assert.deepEqual(inWords({ metric: 'air_pressure', value: 1013, unit: 'hPa' }), { name: 'Air pressure', text: '1013 hPa', danger: false })
})

test('temperature and humidity come first', () => {
  assert.deepEqual(inOrder(NODE).map(r => r.metric), ['temperature', 'humidity', 'smoke', 'flame', 'motion'])
})

test('the label on the picture: two values, and a danger before everything else', () => {
  assert.equal(shortLine(NODE), '24.6 °C · 48 %')
  assert.equal(shortLine(NODE.map(r => r.metric === 'flame' ? { ...r, value: 1 } : r)), 'Flame detected')
  assert.equal(shortLine(NODE.map(r => r.metric === 'motion' ? { ...r, value: 1 } : r)), '24.6 °C · 48 %')      // motion is no danger
  assert.equal(shortLine([]), 'no values')
  assert.ok(!/state/.test(shortLine(NODE)))
})
