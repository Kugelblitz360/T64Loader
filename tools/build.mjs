import { execFileSync } from 'node:child_process'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { profiles } from './profiles.mjs'

process.chdir(fileURLToPath(new URL('../', import.meta.url)))
const source = readFileSync('src/T64Loader_V6.asm', 'utf8')
mkdirSync('build', { recursive: true })

// ACME on PATH is the default. An optional local WASI build also works.
async function assemble(args) {
  if (!process.env.ACME_WASM) {
    execFileSync(process.env.ACME || 'acme', args, { cwd: 'build', stdio: 'inherit' })
    return
  }
  const { WASI } = await import('node:wasi')
  const wasi = new WASI({
    version: 'preview1', args: ['acme', ...args],
    preopens: { '.': process.cwd() + '/build' }, returnOnExit: true,
  })
  const { instance } = await WebAssembly.instantiate(
    readFileSync(process.env.ACME_WASM), wasi.getImportObject())
  if (wasi.start(instance)) throw new Error('ACME failed')
}

for (const { name, size, options } of profiles) {
  let text = source
  for (const [key, value] of Object.entries(options)) {
    const assignment = new RegExp('^' + key + '[ \\t]*=[ \\t]*[$a-fA-F0-9]+', 'gm')
    if (text.match(assignment)?.length !== 1) throw new Error('Check option ' + key)
    text = text.replace(assignment, key + ' = ' + value)
  }
  writeFileSync('build/' + name + '.asm', text)
  const file = name + '.bin'
  await assemble(['-f', 'plain', '-o', file, '-l', name + '.sym', name + '.asm'])
  const bytes = readFileSync('build/' + file)
  if (bytes.length !== size) throw new Error('Unexpected size for ' + file)
  if (process.argv.includes('--check') && !bytes.equals(readFileSync('bin/' + file))) {
    throw new Error('Build differs from bin/' + file)
  }
  console.log(file, bytes.length, 'bytes')
}
