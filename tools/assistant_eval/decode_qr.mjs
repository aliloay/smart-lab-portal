// The phone page's own marker reader (jsQR, the one an iPhone uses) on raw pictures (2026-12-30).
//   node tools/assistant_eval/decode_qr.mjs < pictures.bin > codes.json
// Input, once per picture: two 32-bit numbers (width, height, little endian) and then width x height x 4 bytes RGBA.
// Same call as frontend/src/lib/qrWorker.ts. Output: one JSON list, the text of each picture's marker or null.
import { createRequire } from 'node:module'
import { readFileSync } from 'node:fs'

const jsQR = createRequire(new URL('../../frontend/package.json', import.meta.url))('jsqr')
const all = readFileSync(0), out = []
for (let at = 0; at + 8 <= all.length;) {
  const w = all.readUInt32LE(at), h = all.readUInt32LE(at + 4), n = w * h * 4
  const r = (jsQR.default ?? jsQR)(new Uint8ClampedArray(all.buffer, all.byteOffset + at + 8, n), w, h, { inversionAttempts: 'dontInvert' })
  out.push(r ? { text: r.data, corners: [r.location.topLeftCorner, r.location.topRightCorner, r.location.bottomRightCorner, r.location.bottomLeftCorner] } : null)
  at += 8 + n
}
process.stdout.write(JSON.stringify(out))
