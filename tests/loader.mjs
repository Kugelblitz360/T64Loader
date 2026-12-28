// Focused instruction harness. The stack stores logical frames. Only carry,
// zero and negative flags are modeled. CHROUT is a trap. No ROMs required.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { profiles } from '../tools/profiles.mjs'

function check({ options, size }, bin, offset, len, kind, sa = 1, start = 0x10fd, verify = 0) {
  const rom = new Uint8Array(1 << 20)
  const m = new Uint8Array(65536)
  const color = new Uint8Array(1024)
  const output = [], speeds = [], s = []
  const base = (options.COMPILEFORBANK || 0) * 8192
  let bank = base / 8192, clock = 0xfc
  let pc = bin.readUInt16LE(2), a = 0, x = 0, y = 0, c = 0, z = 0, n = 0
  rom.set(bin, base)

  function rd(i) {
    if (i >= 0x8000 && i < 0xa000 && bank < 128) return rom[8192 * bank + i - 0x8000]
    if (i === 0xd030 && m[1] === 0x37) return clock
    return m[i]
  }
  function wr(i, v) {
    if (m[1] === 0x37) {
      if (i >= 0xd800 && i < 0xdc00) { color[i - 0xd800] = v; return }
      if (i === 0xde00) { bank = v; return }
      if (i === 0xd030) { clock = v; speeds.push(v); return }
    }
    m[i] = v
  }
  const f = () => rd(pc++)
  const w = () => f() + 256 * f()
  function nz(v) { v &= 255; z = +(v === 0); n = v >> 7; return v }
  function add(v) { c = +(v > 255); return nz(v) }
  function cmp(v, b) { c = +(v >= b); nz(v - b) }
  function branch(flag) { const d = f(); if (flag) pc += d > 127 ? d - 256 : d }
  function run() {
    for (let j = 0; j < 3000000; j++) {
      const op = f()
      switch (op) {
        case 0x08: s.push(c); break;
        case 0x09: a=nz(a|f()); break;
        case 0x0a: a=add(2*a); break;
        case 0x0d: a=nz(a|rd(w())); break;
        case 0x18: c=0; break;
        case 0x19: a=nz(a|rd(w()+y)); break;
        case 0x20: {let i=w(); if(i==0xffd2){output.push(a)}else{s.push(pc); pc=i}; break}
        case 0x28: c=s.pop(); break;
        case 0x29: a=nz(a&f()); break;
        case 0x30: branch(n); break;
        case 0x38: c=1; break;
        case 0x48: s.push(a); break;
        case 0x4a: c=a&1; a=nz(a>>1); break;
        case 0x4c: pc=w(); break;
        case 0x58: break;
        case 0x60: if(!s.length)return; pc=s.pop(); break;
        case 0x65: a=add(a+rd(f())+c); break;
        case 0x68: a=nz(s.pop()); break;
        case 0x69: a=add(a+f()+c); break;
        case 0x6a: {let t=a; a=nz((a>>1)+128*c); c=t&1; break}
        case 0x6d: a=add(a+rd(w())+c); break;
        case 0x78: break; // SEI, no asynchronous IRQ in this harness
        case 0x84: wr(f(),y); break;
        case 0x85: wr(f(),a); break;
        case 0x86: wr(f(),x); break;
        case 0x88: y=nz(y-1); break;
        case 0x8a: a=nz(x); break;
        case 0x8d: wr(w(),a); break;
        case 0x8e: wr(w(),x); break;
        case 0x90: branch(!c); break
        case 0x98: a=nz(y); break;
        case 0x99: wr(w()+y,a); break;
        case 0xa0: y=nz(f()); break;
        case 0xa2: x=nz(f()); break;
        case 0xa4: y=nz(rd(f())); break;
        case 0xa5: a=nz(rd(f())); break;
        case 0xa6: x=nz(rd(f())); break;
        case 0xa8: y=nz(a); break;
        case 0xa9: a=nz(f()); break;
        case 0xaa: x=nz(a); break;
        case 0xac: y=nz(rd(w())); break;
        case 0xad: a=nz(rd(w())); break;
        case 0xae: x=nz(rd(w())); break;
        case 0xb0: branch(c); break;
        case 0xb1: {let i=f(); a=nz(rd(m[i]+256*m[i+1]+y)); break}
        case 0xb9: a=nz(rd(w()+y)); break;
        case 0xbd: a=nz(rd(w()+x)); break;
        case 0xc0: cmp(y,f()); break;
        case 0xc6: {let i=f(); wr(i,nz(rd(i)-1)); break}
        case 0xc8: y=nz(y+1); break;
        case 0xc9: cmp(a,f()); break;
        case 0xca: x=nz(x-1); break;
        case 0xcd: cmp(a,rd(w())); break;
        case 0xd0: branch(!z); break;
        case 0xd8: break;
        case 0xd9: cmp(a,rd(w()+y)); break;
        case 0xe0: cmp(x,f()); break;
        case 0xe6: {let i=f(); wr(i,nz(rd(i)+1)); break}
        case 0xe8: x=nz(x+1); break;
        case 0xe9: a=add(a+255-f()+c); break;
        case 0xed: a=add(a+255-rd(w())+c); break;
        case 0xee: {let i=w(); wr(i,nz(rd(i)+1)); break}
        case 0xf0: branch(z); break;
        default: throw Error('Unsupported opcode ' + op + ' at ' + (pc - 1).toString(16))
      }
    }
    throw Error('Instruction limit exceeded')
  }

  run() // Install into RAM via the second header vector.
  const end = start + len
  const dest = !sa && options.SECOND_ADDR ? 0x20fe : start
  const t = base + size
  // A deleted slot followed by an active PRG named BC.
  rom[t + 34] = 2
  rom.set([1, 130, start & 255, start >> 8, end & 255, end >> 8,
    0, 0, offset & 255, offset >> 8, offset >> 16], t + 96)
  rom.set([66, 67], t + 112)
  if (kind === '$') {
    rom[t + 34] = 10
    for (let i = 2; i < 10; i++) rom[t + 64 + i * 32] = 1
  }
  for (let i = 0; i < len; i++) rom[t + offset + i] = (i * 7 + 5) & 255
  m[1] = 0x36
  bank = 128
  m[0xbb] = 0
  m[0xbc] = 8
  m[0xb7] = kind.length
  m[0xb9] = sa
  m[0xc3] = 0xfe
  m[0xc4] = 0x20
  m.set(Buffer.from(kind), 0x800)
  const load = () => { pc = m[0x330] + 256 * m[0x331]; a = verify; run() }
  if (kind === 'auto') {
    rom.copyWithin(t + 64, t + 96, t + 128)
    rom.set(Buffer.from('!10FD'), t + 80)
    rom[t + offset] = 0x60 // RTS sentinel
    bank = base / 8192
    m[1] = 0x37
    // Enter the cold-start parser after the ROM initialization calls.
    const parser = bin.indexOf(Buffer.from([0xad, 0x40, 0x80 + size / 256]))
    assert.ok(parser >= 0)
    pc = 0x8000 + parser
    run()
    assert.equal(pc, 0x10fe)
    assert.equal(bank, 128)
    c = 1
    pc = m[0x332] + 256 * m[0x333]
    run()
    assert.equal(c, 0)
    m[0xb7] = 1
    m[0x800] = 81
    load()
    assert.ok(c && a === 4)
    m[0xb7] = 0
    load()
    assert.ok(!c && !s.length && pc !== 0x10fe && bank === 128 && m[1] === 55 && clock === 252)
    return
  }
  load()
  assert.deepEqual([m[1], bank, clock, s.length], [54, 128, 252, 0])
  if (kind === '$') {
    assert.equal(c, 0)
    assert.equal(output.length, 7 * 17)
    return
  }
  if (verify || t + offset + len > rom.length || end > 65536 ||
      (options.LOAD_UNDER_0400 === 0 && dest < 1024) ||
      kind === 'Q' || kind.length > 16 || !len) {
    assert.deepEqual([c, a], [1, 4])
    return
  }
  assert.deepEqual(speeds, options.C128_FAST ? [253, 252] : [])
  const data = options.COLORRAMFIX && dest === 0xd800 && len <= 1024
    ? color.slice(0, len) : m.slice(dest, dest + len)
  const expected = (dest + len) & 65535
  assert.deepEqual([c, x + 256 * y, m[174] + 256 * m[175]], [0, expected, expected])
  assert.equal(data.length, len)
  assert.ok(data.every((b, i) => b === ((i * 7 + 5) & 255)))
}

for (const profile of profiles) {
  const { name, size, options } = profile
  const bin = readFileSync(new URL('../bin/' + name + '.bin', import.meta.url))
  assert.equal(bin.length, size)
  assert.equal(bin.subarray(4, 9).toString('hex'), 'c3c2cd3830')
  const edge = 8192 - size, page = 65536 - size
  const last = 1048575 - (options.COMPILEFORBANK || 0) * 8192 - size
  const cases = [[edge - 1, 100, 'auto']]
  for (const off of [edge - 1, edge, edge + 1, page - 1, page, 65535, 65536, 0xd3ffa]) {
    for (const len of [0, 1, 3, 256, 16400]) {
      for (const sa of [0, 1]) cases.push([off, len, 'BC', sa])
    }
  }
  for (const key of ['Q', 'B'.repeat(17), '*', '', 'B']) cases.push([1000, 256, key])
  if (options.ENABLEDIRECTORY) cases.push([1000, 256, '$'])
  for (const [len, dest] of [[1024, 0xd800], [1025, 0xd800], [256, 0xff00],
    [257, 0xff00], [500, 0xd000], [100, 0x8000], [1, 0x400]]) {
    cases.push([edge - 24, len, 'BC', 1, dest])
  }
  if (options.LOAD_UNDER_0400 === 0) cases.push([1000, 1, 'BC', 1, 0x3ff])
  cases.push([last, 2, 'BC'], [last, 1, 'BC'], [1000, 256, 'BC', 1, 2048, 1])
  for (const args of cases) {
    try { check(profile, bin, ...args) }
    catch (error) { console.error(name, args); throw error }
  }
  console.log(name, cases.length, 'passed')
}
