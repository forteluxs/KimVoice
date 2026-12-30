import {api} from '../api'
import {analyze} from './story'
import {recording,type Recording,type Selection} from './selection'

export async function load(source:File|Selection){
  let bpm:number|undefined,file:Blob,brand='',lyrics='',label=''
  if(!(source instanceof File)){
    const job=await api<Recording>('jobs/'+source.job)
    const selected=recording(job,source)
    const response=await fetch(selected.url)
    if(!response.ok)throw Error('missing')
    file=await response.blob()
    bpm=selected.bpm
    brand=selected.brand
    lyrics=selected.lyrics
    label=selected.label
  }else file=source
  if(file.size>32*1024**2)throw Error('size')
  const ctx=new OfflineAudioContext(2,1,48000)
  const audio=await ctx.decodeAudioData(await file.arrayBuffer())
  if(audio.duration<.5||audio.duration>60.05||audio.numberOfChannels>2)throw Error('size')
  const score=analyze(audio.getChannelData(0),audio.sampleRate,bpm)
  return {file,brand,lyrics,label,audio,score,duration:audio.duration}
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
