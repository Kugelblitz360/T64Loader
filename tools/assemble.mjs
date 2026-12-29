import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
// ACME on PATH is the default. An optional local WASI build also works.
export async function assemble(args) {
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
