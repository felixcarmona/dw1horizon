// node online_image.mjs SCRATCH RAM OUT: the referee's start state for one arena. RAM is the 8 MB memory of a game
// held at tick 0 of an online fight (online_battle.py client --ram0); SCRATCH holds b2.wasm, b.map and ref/syms.json
// (bootstrap.sh, then snapshot_symbols.py on the same build's ELF and this RAM). Writes OUT.wasm (the module with its
// function table filled, the same for every arena of this build) and OUT.img (4 KB page records: u32 offset, 4096
// bytes): the dump at its own addresses, the game's globals moved to the module's, pointers to code made table
// indices and pointers to globals moved. Only the first 2 MB are scanned for pointers: the extra RAM (the mailbox,
// the state images, the stats kept for after the fight) holds none and is copied as it is.
import fs from 'fs';
import {patch} from './patch.mjs';
import {funcTypes} from './wtypes.mjs';

const [W, ramPath, out] = process.argv.slice(2).map((p, i) => i === 0 ? p.replace(/\/?$/, '/') : p);
const syms = JSON.parse(fs.readFileSync(W + 'ref/syms.json'));
const wmap = {};
for (const l of fs.readFileSync(W + 'b.map', 'utf8').split('\n')) {
  const m = l.match(/^([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)\s+\S+:\(\.\w+\.([^)]+)\)/);
  if (m) (wmap[m[4]] ||= []).push({addr: parseInt(m[1], 16), size: parseInt(m[3], 16)});
}
const wasm = fs.readFileSync(W + 'b2.wasm');
const mod = new WebAssembly.Module(wasm);
const impObj = {};
for (const i of WebAssembly.Module.imports(mod)) if (i.kind === 'function') (impObj[i.module] ||= {})[i.name] = () => 0;
const inst = await WebAssembly.instantiate(mod, impObj);
const ex = inst.exports;
const u8 = new Uint8Array(ex.memory.buffer);
const FT = funcTypes(wasm);
// every exported function gets a table index; functions returning a value get a void adapter too (patch.mjs)
const tbl = ex.__indirect_function_table, fidx = {}, fidxRaw = {}, slots = [], L0 = tbl.length;
const ADAPT = new WebAssembly.Module(Uint8Array.from([0, 0x61, 0x73, 0x6d, 1, 0, 0, 0, 1, 8, 2, 0x60, 0, 0, 0x60, 1, 0x7f, 0, 2, 7, 1, 1, 0x65, 1, 0x66, 0, 0, 3, 2, 1, 1, 7, 5, 1, 1, 0x67, 0, 1, 10, 6, 1, 4, 0, 0x10, 0, 0x0b]));
for (const [n, f] of Object.entries(ex)) {
  if (typeof f !== 'function') continue;
  const i = tbl.length;
  tbl.grow(1);
  const g = FT[n] === '>' ? new WebAssembly.Instance(ADAPT, {e: {f}}).exports.g : f;
  tbl.set(i, g);
  fidx[n] = i;
  slots.push([i, n, g !== f ? 'a' : 'f']);
  if (g !== f) {
    const j = tbl.length;
    tbl.grow(1);
    tbl.set(j, f);
    fidxRaw[n] = j;
    slots.push([j, n, 'f']);
  }
}
const ram = Buffer.from(fs.readFileSync(ramPath));
if (ram.length !== 0x800000) throw new Error(`RAM is ${ram.length} bytes, want 8 MB`);
const R = 0x80000000;
const objs = syms.objs.filter(o => o[2] > 0).map(o => ({name: o[0], addr: o[1], size: o[2]})).sort((a, b) => a.addr - b.addr);
const fbyaddr = {};
for (const [n, [a]] of Object.entries(syms.funcs)) fbyaddr[a] = n;
function findObj(v) {
  let lo = 0, hi = objs.length - 1, r = -1;
  while (lo <= hi) { const m = (lo + hi) >> 1; if (objs[m].addr <= v) { r = m; lo = m + 1 } else hi = m - 1 }
  for (let i = r; i >= 0 && i > r - 4; i--) if (v < objs[i].addr + objs[i].size) return objs[i];
  return null;
}
const mapped = new Map();
for (const o of objs) {
  const l = wmap[o.name];
  if (l) mapped.set(o, (l.find(x => x.size === o.size) || l[0]).addr);
}
// Model files (TMD and animation streams): their int16 animation words can look like pointers (0x8012ff87), and moving
// them changes the animation. Inside one, only pointers into the same file are real (the TMD mapped by
// GsMapModelingData). The files: the model buffers among the globals (not the overlays' GsDOBJ2 tables, *_OBJECTS: their
// pointers are real; a size rule used to drop the partner's and the tamer's buffers, 28 * 3584 and 28 * 2048 bytes, and
// the Agumon kit's attack animation then read a moved word as a bone index and wrote past the momentum table), and the
// NPC models' malloc3 blocks (the word before the data is the block's size in 8-byte units, its 8-byte header included).
const files = objs.filter(o => /MODEL/.test(o.name) && o.size >= 1024 && !/OBJECTS$/.test(o.name)).map(o => [o.addr, o.addr + o.size]);
for (const o of objs.filter(o => o.name === 'NPC_MODELS')) {
  for (let i = 0; i + 28 <= o.size; i += 28) {
    const mmd = ram.readUInt32LE(o.addr - R + i + 12), units = mmd >= R + 0x10000 && mmd < R + 0x200000 ? ram.readUInt32LE(mmd - R - 4) : 0;
    if (ram.readUInt32LE(o.addr - R + i) && units > 1 && units < 0x8000) files.push([mmd, mmd - 8 + units * 8]);
  }
}
// A model file is its header (the TMD's offset, the animation table's), the TMD, then the animation table and the
// animations: GsMapModelingData's pointers are in the TMD only, so a word in the animations is never moved, even one
// that looks like a pointer into the file (a pair of animation words such as 0x8016e33c, inside the partner's buffer).
for (const f of files) {
  const t = ram.readUInt32LE(f[0] - R + 4);
  f[2] = t >= 8 && f[0] + t <= f[1] ? f[0] + t : f[1];
}
const fileOf = a => files.find(([lo, hi]) => a >= lo && a < hi);
let nf = 0, ng = 0, nfmiss = 0, nfile = 0;
for (let off = 0x10000; off < 0x200000; off += 4) {
  const a = R + off;
  if (a >= syms.textLo && a < syms.textHi && !findObj(a)) continue; // code; jump tables are objects inside it
  const v = ram.readUInt32LE(off);
  if (v < 0x80010000 || v >= 0x80200000) continue;
  const file = fileOf(a);
  if (file && (a >= file[2] || !(v >= file[0] && v < file[1]))) { nfile++; continue; }
  if (fbyaddr[v] !== undefined) {
    const ho = findObj(a);
    const raw = ho && /jtbl|SUB_OPCODE|OPCODE_HANDLERS/.test(ho.name) && fidxRaw[fbyaddr[v]] !== undefined;
    const i = raw ? fidxRaw[fbyaddr[v]] : fidx[fbyaddr[v]];
    if (i !== undefined) { ram.writeUInt32LE(i, off); nf++ } else nfmiss++;
    continue;
  }
  const o = findObj(v);
  if (o && mapped.has(o)) { ram.writeUInt32LE((mapped.get(o) + (v - o.addr)) >>> 0, off); ng++ }
}
const P0 = new Set();
for (let o = 0; o < u8.length; o += 4096) for (let i = o; i < o + 4096; i++) if (u8[i]) { P0.add(o); break }
u8.set(ram, R);
let copied = 0;
for (const [o, w] of mapped) if (w !== o.addr) { u8.set(ram.subarray(o.addr - R, o.addr - R + o.size), w); copied++ }
const missing = ['BTL_OL', 'COMBAT_DATA_PTR', 'ENTITY_TABLE', 'BATTLE_FRAME_COUNT'].filter(n => ![...mapped.keys()].some(o => o.name === n));
if (missing.length) throw new Error('not moved to the module: ' + missing.join(' '));
patch(wasm, slots, L0, tbl.length, ex, u8, P0, out);
console.log(JSON.stringify({functions: nf, functions_missing: nfmiss, pointers: ng, model_words_kept: nfile, model_files: files.length, globals: copied, unmapped: objs.length - mapped.size}));
