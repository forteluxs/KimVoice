import {schedule,type MixerConfig} from './automation'
import {media} from '../api'
import type {Asset,Mix} from './model'

// Fast audition of the edit. Offline export owns vocal FX, ducking and mastering.
export async function preview(ctx:AudioContext,mix:Mix,assets:Asset[],position:number,seek:(n:number)=>void,finish:()=>void,config?:MixerConfig,meters?:Map<number,HTMLMeterElement>){
  await ctx.resume()
  const solo=mix.tracks.some(t=>t.solo)
  const tracks=mix.tracks.filter(t=>!t.mute&&(!solo||t.solo))
  const buffers=new Map<string,AudioBuffer>()
  const ids=new Set(tracks.flatMap(t=>t.clips.map(c=>c.asset)))
  if(!ids.size)throw Error('Tambahkan klip / Add a clip')
  // Decode each unique source only once. Bound the decoded working set on laptops.
  const duration=assets.reduce((sum,a)=>sum+(ids.has(a.id)?a.duration:0),0)
  if(duration>1200000)throw Error('Pratinjau maksimal 20 menit sumber. Ekspor mix / Over 20 min of source audio. Export the mix')
  for(const id of ids){
    if(ctx.state==='closed')return
    const res=await fetch(media(id))
    if(!res.ok)throw Error('Impor ulang aset / Reimport asset')
    buffers.set(id,await ctx.decodeAudioData(await res.arrayBuffer()))
  }
  if(ctx.state==='closed')return
  const time=ctx.currentTime+.06
  const output=ctx.createDynamicsCompressor()
  output.connect(ctx.destination)
  const probes:{meter:HTMLMeterElement,analyser:AnalyserNode}[]=[]
  const samples=new Float32Array(2048)
  for(const t of tracks){
    if(!t.clips.length)continue
    const split=ctx.createChannelSplitter(2), join=ctx.createChannelMerger(2)
    const input=ctx.createGain()
    let node:AudioNode=input
    config?.hz.forEach((hz,i)=>{
      const db=t.eq?.[i]??0
      if(!db)return
      const filter=ctx.createBiquadFilter()
      filter.type='peaking';filter.frequency.value=hz;filter.Q.value=1;filter.gain.value=db
      node.connect(filter);node=filter
    })
    const volume=ctx.createGain()
    schedule(volume.gain,t.automation??[],position,time)
    node.connect(volume);volume.connect(split)
    join.connect(output)
    const meter=meters?.get(mix.tracks.indexOf(t))
    for(const ch of [0,1]){
      const level=ctx.createGain()
      level.gain.value=10**(t.gain/20)*Math.sqrt(1+(ch?1:-1)*t.pan)
      split.connect(level,ch);level.connect(join,0,ch)
      if(meter){
        const analyser=ctx.createAnalyser()
        analyser.fftSize=samples.length
        level.connect(analyser)
        probes.push({meter,analyser})
      }
    }
    for(const c of t.clips){
      const elapsed=Math.max(0,position-c.start)
      if(elapsed>=c.length)continue
      const src=ctx.createBufferSource(),gain=ctx.createGain()
      src.buffer=buffers.get(c.asset)!
      src.loop=c.loop;src.loopStart=c.offset/1000;src.loopEnd=src.buffer.duration
      gain.channelCountMode='explicit';gain.channelCount=2
      src.connect(gain);gain.connect(input)
      const start=time+Math.max(0,c.start-position)/1000
      const end=start+(c.length-elapsed)/1000
      const fade=gain.gain
      fade.setValueAtTime(Math.min(1,c.attack?elapsed/c.attack:1,c.release?(c.length-elapsed)/c.release:1),start)
      if(elapsed<c.attack)fade.linearRampToValueAtTime(1,start+(c.attack-elapsed)/1000)
      if(c.release){
        if(elapsed<c.length-c.release)fade.setValueAtTime(1,end-c.release/1000)
        fade.linearRampToValueAtTime(0,end)
      }
      src.start(start,src.loopStart+elapsed/1000%(src.buffer.duration-src.loopStart))
      src.stop(end)
    }
  }
  const frame=()=>{
    if(ctx.state==='closed')return
    const ms=position+Math.max(0,Math.round((ctx.currentTime-time)*1000))
    if(ms>=mix.seconds*1000){finish();return}
    for(const {meter} of probes)meter.value=meter.min
    for(const {meter,analyser} of probes){
      analyser.getFloatTimeDomainData(samples)
      let peak=0
      for(const x of samples)peak=Math.max(peak,Math.abs(x))
      meter.value=Math.max(meter.value,20*Math.log10(Math.max(peak,1e-6)))
    }
    seek(ms);requestAnimationFrame(frame)
  }
  frame()
}
