// Standalone experimental build. V6 stays byte-identical.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { assemble } from './assemble.mjs'

process.chdir(fileURLToPath(new URL('../', import.meta.url)))
mkdirSync('build', { recursive: true })
const code = readFileSync('src/channels.asm', 'utf8')
writeFileSync('build/channels.asm',code)
await assemble(['-f','plain','-o','T64Loader_Channels.bin','-l','channels.sym','channels.asm'])
const bin = readFileSync('build/T64Loader_Channels.bin')
if (bin.length % 256 || bin.subarray(-256,-248).toString() !== 'T64REL01') throw Error('Bad metadata page')
console.log(bin.length,'bytes,', (8192-bin.length-64)/32, 'directory slots')
if (process.argv.includes('--check') && !bin.equals(readFileSync('bin/T64Loader_Channels.bin'))) throw Error('Prototype differs')
