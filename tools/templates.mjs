// Generate bank and slot relocation tables by comparing controlled ACME builds.
// Flag bits: fast, flicker, colour, secondary address, directory.
import { readFileSync as read, writeFileSync as write, mkdirSync } from 'node:fs'
import { deflateSync } from 'node:zlib'
import { fileURLToPath } from 'node:url'
import { assemble } from './assemble.mjs'
process.chdir(fileURLToPath(new URL('../', import.meta.url)))
mkdirSync('build', { recursive: true })
write('build/diskfirst.asm',read('src/diskfirst.asm'))
const flags = ['C128_FAST','FLICKER','COLORRAMFIX','SECOND_ADDR','ENABLEDIRECTORY']
const archive = {}
const check = process.argv.includes('--check')
const families = ['compact','full','standard','mdx']
for (const family of families) {
  const mdx = family === 'mdx'
  const source = read(mdx ? 'src/channels.asm' : 'src/T64Loader_V6.asm','utf8')
  for (let mask=0; mask<128; mask++) {
    if ((mask & 96) === 64) continue // disk-first always includes fallback
    async function build(bank, count=10, address=0x33c) {
      const defs = Object.fromEntries(flags.map((k,i)=>[k,(mask>>i)&1]))
      defs.COMPILEFORBANK = bank
      defs.RAMSTART = address
      let code = source
      const args = ['-DDISK_FIRST='+((mask>>6)&1),'-DDRIVE8_FALLBACK='+((mask>>5)&1)]
      if (mdx) {
        defs.MAX_CHANNELS = count
        for (const [k,v] of Object.entries(defs)) args.push('-D'+k+'='+v)
      } else {
        // Instrument the temporary assembly only. Keep the V6 source unchanged.
        code = code.replace(/^    lda DIR\r?\n    beq basic/m, 'autoCheck:\n$&')
        defs.ALT_CRT_INIT = +(family !== 'compact')
        defs.LOAD_UNDER_0400 = +(family === 'standard')
        for (const [k,v] of Object.entries(defs)) {
          const pattern = new RegExp('^'+k+'[ \\t]*=.*','m')
          if (!pattern.test(code)) throw Error(k)
          code = code.replace(pattern,k+' = '+v)
        }
      }
      write('build/template.asm',code)
      await assemble([...args,'-f','plain','-o','template.bin','-l','template.sym','template.asm'])
      const bin = read('build/template.bin')
      const sy = Object.fromEntries([...read('build/template.sym','utf8').matchAll(/^\s*(\w+)\s*=\s*\$([a-f0-9]+)/gmi)].map(m=>[m[1],parseInt(m[2],16)]))
      const ram = (mdx ? sy.ramEnd : Math.max(sy.endRam,sy.names+16))-address
      if (!(ram>0 && ram<=196) || (mdx && ram!==85+4*count)) throw Error('bad footprint')
      const auto = mdx ? [] : [sy.autoCheck-0x8000,sy.image-0x8000+sy.target-sy.RAMSTART+1,sy.launch]
      if(auto.some(n=>!Number.isInteger(n))) throw Error('missing autostart label')
      return { bin,ram,auto }
    }
    const key = family+'-'+mask
    for (const bank of [0,1]) {
      const {bin,ram,auto} = await build(bank)
      const offsets = [], slots = []
      if (bank) {
        const other = (await build(127)).bin
        for (let i=0;i<bin.length;i++) if (other[i]!==bin[i]) {
          if (bin[i]!==1 || other[i]!==127) throw Error('unexpected bank relocation')
          offsets.push(i)
        }
        if (offsets.length!==(mdx?3:2)) throw Error(key+' bank count '+offsets)
      }
      if (mdx) {
        const other = (await build(bank,9)).bin
        for (let i=0;i<bin.length;i++) if (other[i]!==bin[i]) slots.push([i,bin[i]-other[i]])
        for(const count of (check ? [1,2,3,4,5,6,7,8] : [1,5])) {
          const patched = Buffer.from(bin)
          for(const [i,d] of slots) patched[i] += (count-10)*d
          for(const i of offsets) patched[i] = 10
          if (!patched.equals((await build(bank*10,count)).bin)) throw Error(key+' slot patch')
        }
      } else if (bank) {
        const patched = Buffer.from(bin)
        for(const i of offsets) patched[i]=11
        if(!patched.equals((await build(11)).bin)) throw Error(key+' bank patch')
      }
      // A pure page change identifies high bytes, including V6 split immediates.
      const page = (await build(bank,10,0xc03c)).bin
      const words = [], dispatch = []
      for (let i=0;i<bin.length;i++) if (bin[i]!==page[i]) {
        if(bin[i]!==3 || page[i]!==0xc0) throw Error('unexpected high byte')
        words.push([!mdx && bin[i-1]===0xa9 && bin[i-6]===0xa9 ? i-5 : i-1, i])
      }
      if (mdx) {
        const shifted = (await build(bank,10,0xc03d)).bin
        for(let i=0;i<bin.length;i++) if(shifted[i]===page[i]-1) dispatch.push(i)
        if(dispatch.length!==2) throw Error('handler dispatch')
      }
      for(const address of (check ? [0xc000,0x68dd,0x1f81] : [0xc0d0])) {
        const bytes=Buffer.from(bin)
        const n=mdx?3:10
        for(const [i,d] of slots) bytes[i] += (n-10)*d
        for(const [lo,hi] of words) {
          const value=bytes[lo]+address-0x3c
          bytes[lo]=value & 255
          bytes[hi]=value>>8
        }
        for(const i of dispatch) bytes.writeUInt16LE(bytes.readUInt16LE(i)+0x3c-(address&255),i)
        const actual=(await build(bank,n,address)).bin
        if(!bytes.equals(actual)) throw Error('RAM patch '+key+' at '+address+' '+bytes.findIndex((v,i)=>actual[i]!==v))
      }
      archive[key+'-'+bank] = [bin.toString('base64'),ram,offsets,slots,auto,words,dispatch]
    }
  }
  console.log(family,'verified')
}
const raw = Buffer.from(JSON.stringify(archive))
const out = deflateSync(raw,{level:9})
write('build/templates.dat',out)
if(check) {
  const {inflateSync} = await import('node:zlib')
  if(!inflateSync(read('bin/templates.dat')).equals(raw)) throw Error('Template mismatch')
}
console.log(Object.keys(archive).length,'templates,',out.length,'bytes')
