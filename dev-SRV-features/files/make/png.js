// Minimal PNG writer (no dependencies): makePng(width, height, seed) -> Buffer.
// Each seed gives a different picture (gradient + stripes + a circle) so every test image is a distinct file.
'use strict';
const zlib = require('zlib');

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(buf) {
  let c = 0xffffffff;
  for (const b of buf) c = CRC_TABLE[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td));
  return Buffer.concat([len, td, crc]);
}

function makePng(w, h, seed) {
  const hue = (seed * 67) % 360;
  const rgb = (hh, s, l) => {  // hsl -> rgb
    const a = s * Math.min(l, 1 - l);
    const f = (n) => { const k = (n + hh / 30) % 12; return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); };
    return [f(0), f(8), f(4)];
  };
  const raw = Buffer.alloc((w * 3 + 1) * h);
  const cx = w * (0.3 + 0.4 * ((seed * 37) % 10) / 10), cy = h / 2, r = Math.min(w, h) / 4;
  for (let y = 0; y < h; y++) {
    raw[y * (w * 3 + 1)] = 0;
    for (let x = 0; x < w; x++) {
      let [R, G, B] = rgb((hue + (x / w) * 60) % 360, 0.6, 0.35 + 0.3 * (y / h));
      if (((x + y + seed * 5) >> 4) % 2 === 0) { R = R * 0.85 | 0; G = G * 0.85 | 0; B = B * 0.85 | 0; }
      if ((x - cx) ** 2 + (y - cy) ** 2 < r * r) [R, G, B] = rgb((hue + 180) % 360, 0.7, 0.55);
      const o = y * (w * 3 + 1) + 1 + x * 3;
      raw[o] = R; raw[o + 1] = G; raw[o + 2] = B;
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0)),
  ]);
}

module.exports = { makePng, crc32 };
if (require.main === module) {
  require('fs').writeFileSync(process.argv[2] || 'test.png', makePng(320, 200, +(process.argv[3] || 1)));
}
