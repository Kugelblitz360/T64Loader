import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { assemble } from './assemble.mjs'

process.chdir(fileURLToPath(new URL('../', import.meta.url)))
mkdirSync('build', { recursive: true })
writeFileSync('build/channels.asm', readFileSync('src/channels.asm'))
const limited = []
for (const fast of [false, true]) {
  const file = fast ? 'T64Loader_Channels_C128.bin' : 'T64Loader_Channels.bin'
  const symbols = fast ? 'channels-fast.sym' : 'channels.sym'
  const flags = fast ? ['-DC128_FAST=1'] : []
  await assemble([...flags, '-f', 'plain', '-o', file, '-l', symbols, 'channels.asm'])
  const bin = readFileSync('build/' + file)
  if (bin.length !== 2048 || bin.subarray(-8).toString() !== 'MDX2MIR1') {
    throw Error('Unexpected size or metadata page in ' + file)
  }
  console.log(file, bin.length, 'bytes,', Math.min(254,Math.floor((8192-bin.length)/24)-1), 'directory slots')
  if (process.argv.includes('--check') && !bin.equals(readFileSync('bin/' + file))) {
    throw Error(file + ' differs')
  }
  for (let count = 1; count < 10; count++) {
    await assemble([...flags, '-DMAX_CHANNELS=' + count, '-f', 'plain', '-o', 'limited.bin', 'channels.asm'])
    const variant = readFileSync('build/limited.bin')
    if (variant.length !== 2048 || variant.subarray(-8).toString() !== 'MDX2MIR1') {
      throw Error('Invalid channel variant ' + count)
    }
    limited.push(variant)
  }
}
// Nine normal prefixes in ascending order followed by nine accelerated ones.
const variants = Buffer.concat(limited)
writeFileSync('build/ChannelLimits.bin', variants)
if (process.argv.includes('--check') && !variants.equals(readFileSync('bin/ChannelLimits.bin'))) {
  throw Error('ChannelLimits.bin differs')
}
