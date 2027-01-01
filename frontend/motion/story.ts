import {lyricLines} from './karaoke'
export const sizes={'9:16':[1080,1920],'1:1':[1080,1080],'16:9':[1920,1080]} as const
export type Ratio=keyof typeof sizes
export type Style='ad'|'comic'|'lyrics'|'explain'|'kajian'
export type Cue={start:number,end?:number,text:string}
export type Score={period:number,offset:number,wave:number[]}
export type Design={brand:string,color:string,style:Style,ratio:Ratio,karaoke?:boolean,captions:boolean,mascot:boolean,logo?:HTMLImageElement}
export type Film=Design & {score:Score,cues:Cue[],duration:number}

// RMS rises every 10 ms. Prefer periodic attacks over a single loud transient.
export function analyze(samples:Float32Array,rate:number,bpm?:number):Score{
  const hop=Math.round(rate/100), wave:number[]=[],flux:number[]=[]
  let last=0
  for(let i=0;i<samples.length;i+=hop){
    let sum=0
    for(let j=i;j<Math.min(i+hop,samples.length);j++)sum+=samples[j]**2
    const energy=Math.sqrt(sum/hop)
    wave.push(energy)
    flux.push(Math.max(0,energy-last))
    last=energy
  }
  let peak=0,lag=50
  for(let k=33;k<=90;k++){
    let value=0
    for(let mult=1;mult<=4;mult++){
      for(let j=k*mult;j<flux.length;j++)value+=flux[j]*flux[j-k*mult]/Math.sqrt(mult)
    }
    // A generator tempo is a prior, not an exact clock.
    if(bpm&&Math.abs(6000/k-bpm)<bpm*.08)value*=1.3
    if(value>peak){peak=value;lag=k}
  }
  const phases=Array(lag).fill(0)
  flux.forEach((v,i)=>phases[i%lag]+=v)
  return {period:lag/100,offset:phases.indexOf(Math.max(...phases))/100,wave}
}

export function storyboard(script:string,brand:string,duration:number,score:Score):Cue[]{
  const lines=lyricLines(script)
  const n=Math.min(lines.length||Math.ceil(duration/3),Math.max(1,Math.floor(duration/.5)))
  const weights=lines.map(line=>Math.sqrt(line.length))
  const total=weights.reduce((a,b)=>a+b,0)||n
  let prev=0,elapsed=0
  return Array.from({length:n},(_,i)=>{
    const target=duration*elapsed/total
    const beat=Math.round((target-score.offset)/score.period)*score.period+score.offset
    const start=i===0?0:Math.min(duration-(n-i)*.25,Math.max(prev+.25,beat))
    const end=i===n-1?lines.length:i+1
    const text=lines.slice(i,end).join(' ')||brand
    elapsed+=weights[i]||1
    prev=start
    return {start,text}
  })
}

export function indexAt(cues:Cue[],time:number){
  const next=cues.findIndex(c=>c.start>time)
  return next<0?cues.length-1:Math.max(0,next-1)
}

export function move(cues:Cue[],i:number,start:number,duration:number){
  if(i<=0||!cues[i]||!Number.isFinite(start))return cues
  const gap=cues[i].end===undefined ? .2 : .001
  const min=cues[i-1].start+gap,max=Math.min(cues[i].end??duration,cues[i+1]?.start??duration)-gap
  if(min>max)return cues
  return cues.map((cue,j)=>i===j?{...cue,start:Math.max(min,Math.min(max,start))}:cue)
}
