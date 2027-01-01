// A single local worker per queued recording. Input: one f32le 16 kHz block per line.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {createInterface} from 'node:readline'
import {join} from 'node:path'

const [, , dir, ...languages] = process.argv
const read = file => readFileSync(join(dir,file))
const module = new WebAssembly.Module(read('kajian-engine.simd.wasm'))
const {exports:x} = new WebAssembly.Instance(module,{env:{now:()=>performance.now()/1000}})
function alloc(bytes){
  const address = x.kt_alloc(bytes.length)
  if(!address)throw Error('WASM allocation failed')
  new Uint8Array(x.memory.buffer,address,bytes.length).set(bytes)
  return address
}
const inflate = lang=>gunzipSync(read(lang+'.gz'))
const vad = inflate('vad')
const detector = alloc(vad)
const err = alloc(Buffer.alloc(512))
const models = languages.map(lang=>{
  const bytes = inflate(lang)
  const ptr = alloc(bytes)
  const model = x.tinyasr_load(ptr,bytes.length,detector,vad.length,err,512)
  x.kt_dealloc(ptr,bytes.length)
  if(!model)throw Error('Invalid model '+lang)
  return [lang,model,alloc(Buffer.from(lang+'\0'))]
})
for await(const line of createInterface({input:process.stdin})){
  const bytes=Buffer.from(line,'base64')
  const audio=alloc(bytes)
  const result={}
  for(const [lang,model,code] of models){
    const ptr=x.kt_decode(model,code,audio,bytes.length/4,4)
    if(!ptr)throw Error('Decoding failed '+lang)
    const buf=Buffer.from(x.memory.buffer)
    result[lang]=JSON.parse(buf.toString('utf8',ptr,buf.indexOf(0,ptr)))
    x.kt_string_free(ptr)
  }
  x.kt_dealloc(audio,bytes.length)
  console.log(JSON.stringify(result))
}
