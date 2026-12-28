import {type Changes,type Comparison,type Note,label} from './model'

export const roots=Array.from({length:12},(_,i)=>label(60+i).slice(0,-1))
export type Mode='major'|'minor'
export type Scale={root:number,mode:Mode}
const intervals={major:[0,2,4,5,7,9,11],minor:[0,2,3,5,7,8,10]}
// Krumhansl–Kessler pitch-class profiles. The score is correlation, not probability.
const profiles={
  major:[6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88],
  minor:[6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17]
}
const pc=(m:number)=>((m%12)+12)%12
function centered(values:number[]){
  const mean=values.reduce((a,b)=>a+b,0)/values.length
  const delta=values.map(x=>x-mean)
  const norm=Math.hypot(...delta)
  return delta.map(x=>norm?x/norm:0)
}
export function detect(notes:Note[]){
  const histogram:number[]=Array(12).fill(0)
  for(const n of notes){
    if(!['stable','vibrato'].includes(n.kind)||n.confidence<.65)continue
    histogram[pc(Math.round(n.sung))]+=(n.end-n.start)*n.confidence
  }
  if(histogram.filter(x=>x>0).length<4)return null
  const weights=centered(histogram)
  const ranked=([ 'major','minor'] as Mode[]).flatMap(mode=>{
    const template=centered(profiles[mode])
    return roots.map((_,root)=>({mode,root,
      score:weights.reduce((sum,v,i)=>sum+v*template[pc(i-root)],0)}))
  }).sort((a,b)=>b.score-a.score)
  if(ranked[0].score<.35)return null
  return {best:ranked[0],alternate:ranked[1],ambiguous:ranked[0].score-ranked[1].score<.1}
}

export function propose(notes:Note[],changes:Changes,scale:Scale|null,strength:number,threshold:number,reference?:Comparison){
  if(reference&&!reference.trusted)return {}
  const targets=reference&&new Map(reference.pairs.map(pair=>[pair.i,-pair.difference]))
  const proposed:Changes={}
  for(const n of notes){
    if(changes[n.i]||n.kind!=='stable'||n.confidence<.7||n.end-n.start<.1||
       n.stepCents==null||Math.abs(n.stepCents)>=25)continue
    const distance=targets?targets.get(n.i):scaleDistance(n,scale)
    if(distance===undefined)continue
    // Leave ambiguous or distant targets for manual decisions.
    if(Math.abs(distance)<threshold||Math.abs(distance)>(targets?60:scale?75:45))continue
    const shift=Math.round(distance*strength/100)
    if(shift)proposed[n.i]={shift}
  }
  return proposed
}

function scaleDistance(n:Note,scale:Scale|null){
  const center=Math.round(n.sung)
  return [center,center-1,center+1]
    .filter(m=>!scale||intervals[scale.mode].includes(pc(m-scale.root)))
    .map(m=>(m-center)*100-n.cents)
    .sort((a,b)=>Math.abs(a)-Math.abs(b))[0]
}
