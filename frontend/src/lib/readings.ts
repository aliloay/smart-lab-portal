/**
 * One value of the environment node in everyday words (2026-12-30): "24.6 °C", "Flame: none". The node stores its
 * yes/no sensors as 0 and 1 with the unit "state", which read as "flam 0state" on the phone.
 */
const YES_NO: Record<string, [string, string, string]> = {
  smoke: ['Smoke or gas', 'none', 'detected'], flame: ['Flame', 'none', 'detected'], water_leak: ['Water leak', 'none', 'detected'],
  motion: ['Motion', 'none', 'yes'], emergency: ['Emergency button', 'not pressed', 'pressed'],
}
const DANGER = new Set(['smoke', 'flame', 'water_leak', 'emergency'])
const ORDER = ['temperature', 'humidity', 'smoke', 'flame', 'water_leak', 'motion']

export type Reading = { metric: string; value: number; unit: string }

export function inWords(r: Reading): { name: string; text: string; danger: boolean } {
  const y = YES_NO[r.metric]
  if (y) return { name: y[0], text: r.value >= 0.5 ? y[2] : y[1], danger: DANGER.has(r.metric) && r.value >= 0.5 }
  const n = Number.isInteger(r.value) ? String(r.value) : r.value.toFixed(1)
  const unit = r.unit === 'C' || r.unit === '°C' ? '°C' : r.unit
  const name = r.metric.replace(/_/g, ' ')
  return { name: name.charAt(0).toUpperCase() + name.slice(1), text: unit ? `${n} ${unit}` : n, danger: false }
}

/** Temperature and humidity first, then the sensors, always in the same order. */
export const inOrder = <T extends Reading>(rs: T[]): T[] => {
  const at = (r: T) => { const i = ORDER.indexOf(r.metric); return i < 0 ? ORDER.length : i }
  return [...rs].sort((a, b) => at(a) - at(b))
}

/** One line for the label on the picture: a danger first, else the two values people ask for. */
export function shortLine(rs: Reading[]): string {
  const bad = rs.map(inWords).filter(w => w.danger)
  if (bad.length) return bad.map(w => `${w.name} ${w.text}`).join(' · ')
  const main = inOrder(rs).filter(r => !YES_NO[r.metric]).slice(0, 2).map(r => inWords(r).text)
  return main.join(' · ') || (rs.length ? 'no alarm' : 'no values')
}
