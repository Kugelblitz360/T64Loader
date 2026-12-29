import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { assemble } from './assemble.mjs'

process.chdir(fileURLToPath(new URL('../', import.meta.url)))
mkdirSync('build', { recursive: true })
writeFileSync('build/channels.asm', readFileSync('src/channels.asm'))
for (const fast of [false, true]) {
  const file = fast ? 'T64Loader_Channels_C128.bin' : 'T64Loader_Channels.bin'
  const symbols = fast ? 'channels-fast.sym' : 'channels.sym'
  const flags = fast ? ['-DC128_FAST=1'] : []
  await assemble([...flags, '-f', 'plain', '-o', file, '-l', symbols, 'channels.asm'])
  const bin = readFileSync('build/' + file)
  if (bin.length % 256 || bin.subarray(-8).toString() !== 'MDX2MIR1') {
    throw Error('Unexpected size or metadata page in ' + file)
  }
  console.log(file, bin.length, 'bytes,', Math.min(254,Math.floor((8192-bin.length)/24)-1), 'directory slots')
  if (process.argv.includes('--check') && !bin.equals(readFileSync('bin/' + file))) {
    throw Error(file + ' differs')
  }
}
