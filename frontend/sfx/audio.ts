/// <reference types="vite/client" />
import type {Hit,Sound} from './plan'

export const rate=48000
const base=import.meta.env.BASE_URL+'sfx/'
export async function catalogue():Promise<Sound[]>{
  const res=await fetch(base+'index.json')
  if(!res.ok)throw Error('kit')
  return res.json()
}
export async function decode(blob:Blob){
  const ctx=new OfflineAudioContext(2,1,rate)
  const a=await ctx.decodeAudioData(await blob.arrayBuffer())
  if(a.numberOfChannels>2||a.duration>10||a.duration<.01)throw Error('duration')
  for(let c=0;c<a.numberOfChannels;c++){
    for(const v of a.getChannelData(c))if(!Number.isFinite(v)||Math.abs(v)>1)throw Error('peak')
  }
  return a
}
export async function read(sound:Sound){
  if(sound.blob)return decode(sound.blob)
  const res=await fetch(base+encodeURIComponent(sound.id)+'.wav')
  if(!res.ok)throw Error(sound.id)
  return decode(await res.blob())
}

export function wav(a:AudioBuffer,minSeconds=0){
  const count=Math.max(a.length,Math.ceil(a.sampleRate*minSeconds))
  const channels=Array.from({length:a.numberOfChannels},(_,i)=>a.getChannelData(i))
  const stride=channels.length*2,size=count*stride
  const view=new DataView(new ArrayBuffer(44+size))
  function label(index:number,s:string){for(let i=0;i<s.length;i++)view.setUint8(index+i,s.charCodeAt(i))}
  label(0,'RIFF');view.setUint32(4,36+size,true);label(8,'WAVEfmt ')
  view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,channels.length,true)
  view.setUint32(24,a.sampleRate,true);view.setUint32(28,stride*a.sampleRate,true)
  view.setUint16(32,stride,true);view.setUint16(34,16,true);label(36,'data');view.setUint32(40,size,true)
  channels.forEach((data,c)=>{
    for(let i=0;i<data.length;i++)view.setInt16(44+stride*i+2*c,Math.round(Math.max(-1,Math.min(1,data[i]))*32767),true)
  })
  return new Blob([view.buffer],{type:'audio/wav'})
}

// A finished soundtrack has no isolated dialogue bus. Use a smoothed activity
// estimate for masking, never classify it as speech or attenuate the source alone.
export function activity(source:AudioBuffer){
  const hop=Math.round(source.sampleRate*.01)
  const levels=new Float32Array(Math.ceil(source.length/hop))
  for(let c=0;c<source.numberOfChannels;c++){
    const data=source.getChannelData(c)
    for(let k=0;k<levels.length;k++){
      let sum=0
      for(let i=k*hop;i<Math.min(data.length,(k+1)*hop);i++)sum+=data[i]*data[i]
      levels[k]=Math.max(levels[k],Math.min(1,Math.sqrt(sum/hop)*20))
    }
  }
  for(let i=1;i<levels.length;i++)levels[i]=Math.max(levels[i],levels[i-1]*.93)
  for(let i=levels.length-2;i>=0;i--)levels[i]=Math.max(levels[i],levels[i+1]*.8)
  return {levels,hop}
}
export async function mixEffects(source:AudioBuffer,hits:Hit[],gain:number,duck:boolean,signal:AbortSignal){
  if(source.sampleRate!==rate)throw Error('sample rate')
  const out=new AudioBuffer({length:source.length,numberOfChannels:2,sampleRate:source.sampleRate})
  const channels=[0,1].map(c=>{
    const data=out.getChannelData(c)
    data.set(source.getChannelData(c%source.numberOfChannels))
    return data
  })
  const control=duck?activity(source):null
  const cache=new Map<string,AudioBuffer>()
  for(const {sound,start,offset,db} of hits){
    signal.throwIfAborted()
    const fx=cache.get(sound.id)??await read(sound)
    if(cache.size>=24)cache.clear()
    cache.set(sound.id,fx)
    const from=Math.round(start*rate),skip=Math.round(offset*rate)
    const n=Math.min(fx.length-skip,source.length-from)
    const level=10**((gain+db)/20),reduction=10**(sound.duck/20)-1
    channels.forEach((dest,c)=>{
      const data=fx.getChannelData(c%fx.numberOfChannels)
      for(let i=0;i<n;i++){
        let mask=1
        if(control){
          const k=(from+i)/control.hop,j=Math.floor(k)
          const a=control.levels[j],b=control.levels[j+1]??a
          mask+=reduction*(a+(b-a)*(k-j))
        }
        const edge=Math.min(1,i/48,(n-i-1)/144)
        dest[from+i]+=data[skip+i]*edge*level*mask
      }
    })
  }
  let peak=0
  for(const data of channels)for(const v of data)peak=Math.max(peak,Math.abs(v))
  const trim=peak > .89 ? .89/peak : 1
  if(trim<1)for(const data of channels)for(let i=0;i<data.length;i++)data[i]*=trim
  return {audio:out,file:wav(out),peak,trim}
}
