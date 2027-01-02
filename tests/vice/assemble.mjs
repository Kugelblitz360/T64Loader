import { mkdirSync, copyFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { assemble } from '../../tools/assemble.mjs'

process.chdir(fileURLToPath(new URL('../../', import.meta.url)))
mkdirSync('build', { recursive: true })
for (const name of ['options', 'gate', 'limits', 'timing', 'channels', 'resident', 'drive8']) {
  copyFileSync('tests/vice/' + name + '.asm', 'build/test-' + name + '.asm')
  await assemble(['-f', 'plain', '-o', 'test-' + name + '.bin', 'test-' + name + '.asm'])
}
