// Render frames of the ASCII knight to a raw file: for each frame, cols*rows of (char, level).
//   node tools/brand/knight_frames.js out.raw cols rows frames '{"scale":30,...}'
const fs = require("fs"), path = require("path");
const assets = path.join(__dirname, "../../site/assets");
const Knight = require(path.join(assets, "knight.js"));
const [out, cols, rows, frames, opts] = [process.argv[2], +process.argv[3], +process.argv[4], +process.argv[5], JSON.parse(process.argv[6] || "{}")];
const file = fs.readFileSync(path.join(assets, "knight.bin"));
const knight = new Knight(file.buffer.slice(file.byteOffset, file.byteOffset + file.length));
const chunks = [];
for (let i = 0; i < frames; i++) {
  const o = Object.assign({ tilt: 0.16, aspect: 11 / 6.6, cx: cols / 2, cy: rows * 0.52, light: [-0.62, 0.62, 0.62], fade: rows * 0.2, board: 4.2 }, opts);
  o.angle = (opts.angle || 0) + (i / frames) * Math.PI * 2 * (opts.turns === undefined ? 1 : opts.turns);
  knight.frame(cols, rows, o);
  const b = Buffer.alloc(cols * rows * 2);
  for (let k = 0; k < cols * rows; k++) { b[k * 2] = knight.light[k] ? knight.glyph[k] : 32; b[k * 2 + 1] = knight.light[k]; }
  chunks.push(b);
}
fs.writeFileSync(out, Buffer.concat(chunks));
