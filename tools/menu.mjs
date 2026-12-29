import { readFileSync, mkdirSync, copyFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { assemble } from './assemble.mjs'

process.chdir(fileURLToPath(new URL('../', import.meta.url)))
mkdirSync('build', { recursive: true })
copyFileSync('src/menu.asm', 'build/menu.asm')
await assemble(['-f', 'plain', '-o', 'T64Menu.bin', '-l', 'menu.sym', 'menu.asm'])
if (process.argv.includes('--check')) {
  if (!readFileSync('build/T64Menu.bin').equals(readFileSync('bin/T64Menu.bin'))) {
    throw Error('Menu template mismatch')
  }
} else {
  copyFileSync('build/T64Menu.bin', 'bin/T64Menu.bin')
}
