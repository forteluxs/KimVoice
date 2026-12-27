import {writeFile} from 'node:fs/promises'
import {extname} from 'node:path'
import {setTimeout as delay} from 'node:timers/promises'

type Format='wav'|'mp3'|'srt'|'json'
export type Options={
  title?:string, voice?:string, model?:'omnivoice'|'laras',language?:'id'|'en'|'ar'|'auto',
  style?:'original'|'dakwah'|'podcast'|'audiobook'|'motivation'|'documentary'|'storytelling',
  natural?:boolean, quality?:'off'|'audio'|'asr', repair?:boolean,
  speed?:number,steps?:number,smart_pause?:boolean,question_intonation?:boolean,
  dictionary?:Record<string,string>,enhance?:boolean,output?:Format[]
}
type Ticket={job_id:string,status:'queued'|'running'|'stopping'|'done'|'failed'|'cancelled',queue_position:number|null}
type Status=Ticket & {total:number,progress:number,voice_id?:string,files?:Partial<Record<Format,string>>}
type Cue={text:string,index:number,start:number,end:number,gap:number,chapter:string}
type Batch=Options & {chapters:{title:string,text:string}[]}
type Speech=Options & {text:string}

function check(id:string){
  if(!/^[a-f0-9]{32}$/.test(id))throw new Error('Invalid ID')
  return id
}

export class KimVoice{
  private origin:string
  private key:string
  constructor({baseUrl=process.env.KIMVOICE_URL||'http://127.0.0.1:7863',apiKey=process.env.KIMVOICE_API_KEY}={}){
    const url=new URL(baseUrl)
    if(url.protocol!=='http:'||!['127.0.0.1','localhost','[::1]'].includes(url.hostname)||url.username||url.password)
      throw new Error('Local HTTP only')
    if(!apiKey)throw new Error('Set KIMVOICE_API_KEY')
    this.origin=url.origin+'/api/v1/'
    this.key=apiKey
  }
  private async request(path:string,body?:object){
    const headers=new Headers({Authorization:'Bearer '+this.key})
    if(body&&!(body instanceof FormData))headers.set('Content-Type','application/json')
    const res=await fetch(this.origin+path,{method:body?'POST':'GET',headers,redirect:'error',
      signal:AbortSignal.timeout(60000),body:body instanceof FormData?body:JSON.stringify(body)})
    if(!res.ok)throw new Error('KimVoice HTTP '+res.status)
    return res
  }
  private async json<T>(path:string,body?:object):Promise<T>{
    return (await this.request(path,body)).json() as Promise<T>
  }
  voices(){return this.json<{id:string,name:string,category:string}[]>('voices')}
  models(){return this.json<{id:string,version:string,profiles:boolean}[]>('models')}
  clone(name:string,clip:Blob,transcript=''){
    const body=new FormData()
    body.set('file',clip,'sample.wav');body.set('name',name);body.set('transcript',transcript)
    return this.json<string>('voices/clone',body)
  }
  status(id:string){return this.json<Status>('jobs/'+check(id))}
  retry(id:string){return this.json<Ticket>('jobs/'+check(id)+'/retry',{})}
  cancel(id:string){return this.json<Ticket>('jobs/'+check(id)+'/cancel',{})}
  timeline(id:string){return this.json<{unit:'ms',duration:number,cues:Cue[]}>('timeline/'+check(id))}
  async wait(id:string,timeoutMs=3600000){
    const end=Date.now()+timeoutMs
    do{
      const job=await this.status(id)
      if(job.status==='done')return job
      if(['failed','cancelled'].includes(job.status))throw new Error(id+' '+job.status)
      await delay(600)
    }while(Date.now()<end)
    throw new Error('Timeout '+id)
  }
  async save(id:string,path:string){
    const key=check(id)
    const routes=new Map([['.wav','audio/'+key],['.mp3','audio/'+key+'?format=mp3'],
      ['.srt','subtitles/'+key],['.json','timeline/'+key]])
    const route=routes.get(extname(path).toLowerCase())
    if(!route)throw new Error('Use WAV, MP3, SRT or JSON')
    const bytes=await (await this.request(route)).arrayBuffer()
    await writeFile(path,new Uint8Array(bytes),{flag:'wx'})
  }
  readonly speech={
    submit:({voice,...options}:Speech)=>this.json<Ticket>('speech',{...options,voice_id:voice}),
    batch:({voice,...options}:Batch)=>this.json<Ticket>('speech/batch',{...options,voice_id:voice}),
    generate:async(options:Speech)=>{
      const {job_id}=await this.speech.submit(options)
      await this.wait(job_id)
      return {jobId:job_id,save:(path:string)=>this.save(job_id,path)}
    }
  }
}
