import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import { profiles } from './profiles.mjs'

const root = new URL('../', import.meta.url)
const lines = [...profiles, { name: 'T64Menu' }, { name: 'ChannelLimits' }, { name: 'T64Loader_Channels' }, { name: 'T64Loader_Channels_C128' }].map(({ name }) => {
  const path = 'bin/' + name + '.bin'
  const hash = createHash('sha256').update(readFileSync(new URL(path, root))).digest('hex')
  return hash + '  ' + path
})
const templates = 'bin/templates.dat'
lines.push(createHash('sha256').update(readFileSync(new URL(templates, root))).digest('hex') + '  ' + templates)
writeFileSync(new URL('SHA256SUMS', root), lines.join('\n') + '\n')
