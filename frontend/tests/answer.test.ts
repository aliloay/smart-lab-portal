// The assistant's answer on the page (2026-12-29): the stream, the plain source names, what the voice says.
import test from 'node:test'
import assert from 'node:assert/strict'
import { foldLine, freshStream, sourceNames, spokenText } from '../src/lib/answer'

type Final = { answer: string; sources?: unknown[] }
const run = (lines: string[]) => lines.reduce((s, l) => foldLine(s, l), freshStream<Final>())

test('text grows while it is written, then the complete answer arrives', () => {
  const s = run(['{"type":"token","text":"The door "}', '{"type":"token","text":"is closed."}',
                 '{"type":"final","answer":"The door is closed.","sources":[]}'])
  assert.equal(s.text, 'The door is closed.')
  assert.equal(s.final?.answer, 'The door is closed.')
  assert.equal(s.error, null)
})

test('a stream that ends early has no complete answer', () => {
  const s = run(['{"type":"token","text":"The door"}'])
  assert.equal(s.final, null)
})

test('a broken line is skipped, not the whole answer', () => {
  const s = run(['{"type":"token","text":"A"}', '{"type":"token","te', '', '[1,2]', 'null', '{"type":"final","answer":"A"}'])
  assert.equal(s.text, 'A')
  assert.equal(s.final?.answer, 'A')
})

test('search steps and route names of an older server never reach the page', () => {
  const s = run(['{"type":"step","text":"step: searching the documents"}', '{"type":"meta","route":"answer","why":"x"}',
                 '{"type":"final","answer":"Yes."}'])
  assert.equal(s.text, '')
  assert.equal(s.final?.answer, 'Yes.')
})

test('an error event is kept', () => {
  assert.equal(run(['{"type":"error","detail":"busy"}']).error, 'busy')
  assert.equal(run(['{"type":"error"}']).error, 'The assistant could not answer.')
})

const now = new Date(2026, 11, 29, 21, 40)
test('live sources show the time, tests their day, documents only their name', () => {
  assert.deepEqual(sourceNames([
    { title: 'Device status', kind: 'live_record', date: new Date(2026, 11, 29, 21, 35).toISOString() },
    { title: 'Camera identity test', kind: 'tested', date: '2026-12-06T12:00:00' },
    { title: 'Door authentication procedure', kind: 'documented', date: '2026-12-01' }], now),
  ['Device status (21:35)', 'Camera identity test (6 Dec 2026)', 'Door authentication procedure'])
  assert.deepEqual(sourceNames([{ title: 'Device status', kind: 'live_record', date: new Date(2026, 10, 24, 20, 5).toISOString() }], now),
    ['Device status (24 Nov 2026)'])
})

test('sources of the same moment show it once', () => {
  const at = new Date(2026, 11, 29, 21, 35).toISOString()
  assert.deepEqual(sourceNames([{ title: 'Alerts', kind: 'live_record', date: at }, { title: 'Maintenance reports', kind: 'live_record', date: at },
                                { title: 'Live device status', kind: 'live_record', date: at }], now),
  ['Alerts', 'Maintenance reports', 'Live device status (21:35)'])
})

test('a file name is never shown, a double source once, at most three', () => {
  assert.deepEqual(sourceNames([{ title: 'docs/ACCESS_FLOW.md', kind: 'documented' }, { title: 'backend\\app\\main.py', kind: 'current_code' },
                                { title: 'agent.py', kind: 'current_code' }], now), ['Project documents'])
  assert.equal(sourceNames(['A', 'B', 'C', 'D'].map(title => ({ title, kind: 'documented' })), now).length, 3)
  assert.deepEqual(sourceNames(undefined, now), [])
  assert.deepEqual(sourceNames([{ title: 'Bookings', kind: 'live_record', date: 'not a date' }], now), ['Bookings'])
})

test('the voice says the first sentences, and the steps when the answer is a list of steps', () => {
  assert.equal(spokenText({ answer: 'The UR5e is offline.', details: ['Last data 5 weeks ago'] }), 'The UR5e is offline.')
  assert.equal(spokenText({ answer: 'Do this step by step:', details: ['1. Check its power', '2. Check the Wi-Fi.'] }),
    'Do this step by step: Check its power. Check the Wi-Fi.')
})
