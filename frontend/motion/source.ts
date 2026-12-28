import {api,media} from '../api'
import {analyze} from './story'

type Music={payload:{bpm?:number,brand?:string,lyrics?:string},result:{best:string,takes?:{id:string}[]}}
export async function load(source:File|string,take?:string){
  let bpm:number|undefined,file:Blob,brand='',lyrics=''
  if(typeof source==='string'){
    const {payload,result}=await api<Music>('jobs/'+source)
    const key=result.takes?.find(row=>row.id===take)?.id??result.best
    const response=await fetch(media(key))
    if(!response.ok)throw Error('missing')
    file=await response.blob()
    bpm=payload.bpm
    brand=payload.brand||''
    lyrics=payload.lyrics||''
  }else file=source
  if(file.size>32*1024**2)throw Error('size')
  const ctx=new OfflineAudioContext(2,1,48000)
  const audio=await ctx.decodeAudioData(await file.arrayBuffer())
  if(audio.duration<.5||audio.duration>60.05||audio.numberOfChannels>2)throw Error('size')
  const score=analyze(audio.getChannelData(0),audio.sampleRate,bpm)
  return {file,brand,lyrics,audio,score,duration:audio.duration}
}

export async function image(file:File){
  if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>5*1024**2)throw Error()
  const img=new Image()
  img.src=URL.createObjectURL(file)
  try{
    await img.decode()
    if(img.width*img.height>16000000)throw Error()
    return img
  }finally{URL.revokeObjectURL(img.src)}
}
