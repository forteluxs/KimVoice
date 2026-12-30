import {media,root} from '../api'

export type Selection={job:string,take?:string,before?:boolean}
const key='motion.take'
const validId=(id:unknown):id is string=>typeof id==='string'&&/^[a-f0-9]{32}$/.test(id)

export function sendToMotion(selection:Selection){
  sessionStorage.setItem(key,JSON.stringify(selection))
}

export function consumeSelection():Selection|undefined{
  const raw=sessionStorage.getItem(key)
  if(!raw)return
  sessionStorage.removeItem(key)
  try{
    const {job,take,before}=JSON.parse(raw)
    if(validId(job)&&(take===undefined||validId(take))&&(before===undefined||typeof before==='boolean'))
      return {job,take,before}
  }catch{/* Ignore damaged handoffs from an earlier tab. */}
}

const masters=['post_mix','post_assist','pitch_master']
export function motionSource(job:{kind:string,state:string}){
  return job.state==='done'&&(job.kind==='music'||masters.includes(job.kind))
}

export type Recording={
  id:string,kind:string,title:string,state:string,
  payload:{bpm?:number,brand?:string,lyrics?:string},
  result:{best?:string,takes?:{id:string}[],mastering?:{preset:string},lufs?:number,before?:{lufs:number}}
}

export function recording(job:Recording,selection:Selection){
  if(!motionSource(job)||job.id!==selection.job||!validId(job.id))throw Error('source')
  const {payload,result,id}=job
  if(job.kind==='music'){
    const take=selection.take??result.best
    if(selection.before||!validId(take)||(take!==result.best&&!result.takes?.some(row=>row.id===take)))throw Error('take')
    return {url:media(take),brand:payload.brand||'',lyrics:payload.lyrics||'',bpm:payload.bpm,label:'ACE · '+take.slice(0,8)}
  }
  const before=selection.before
  if(selection.take||(before&&(job.kind!=='post_assist'||!result.before)))throw Error('master')
  const stats=before?result.before:result
  const version=job.kind==='post_assist'?(before?'A':'B'):''
  const label=['Master',version,!before&&result.mastering?.preset,
    stats?.lufs!=null&&stats.lufs+' LUFS',id.slice(0,8)].filter(Boolean).join(' · ')
  return {url:before?root+'post/comparisons/'+id:media(id),brand:job.title.replace(/\.wav$/i,'').slice(0,42),
    lyrics:'',bpm:undefined,label}
}
