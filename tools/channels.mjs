// Standalone experimental build. V6 stays byte-identical.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { assemble } from './assemble.mjs'

process.chdir(fileURLToPath(new URL('../', import.meta.url)))
mkdirSync('build', { recursive: true })
const source = readFileSync('src/T64Loader_V6.asm', 'utf8').replaceAll('\r','')
const marker = '!if rawEnd > $8300'
if (!source.includes(marker) || !source.includes('    sta $0333')) throw Error('Unexpected V6 layout')
const code = source.slice(0, source.indexOf(marker))
  .replace(/^ALT_CRT_INIT += 1/m,'ALT_CRT_INIT = 0')
  .replace(/^LOAD_UNDER_0400 += 1/m,'LOAD_UNDER_0400 = 0')
  .replace('    sta $0333','    sta $0333\n    jsr chInstall')
  .replace('    beq next\n    lda $b7', '    beq next\n    iny\n    lda (ptr),y\n    cmp #$82\n    bne next\n    lda $b7')
  .replace('search:', `search:
    lda $b7
    cmp #1
    bne +
    lda names
    cmp #$24
    bne +
    lda #<catalogueEntry
    sta ptr
    lda #>catalogueEntry
    sta ptr+1
    jmp found
+`)
  + readFileSync('src/channels.asm','utf8')
writeFileSync('build/channels.asm',code)
await assemble(['-f','plain','-o','T64Loader_Channels.bin','-l','channels.sym','channels.asm'])
const bin = readFileSync('build/T64Loader_Channels.bin')
if (bin.length % 256 || bin.subarray(-256,-248).toString() !== 'T64REL01') throw Error('Bad metadata page')
console.log(bin.length,'bytes,', (8192-bin.length-64)/32, 'directory slots')
if (process.argv.includes('--check') && !bin.equals(readFileSync('bin/T64Loader_Channels.bin'))) throw Error('Prototype differs')
