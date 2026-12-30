import type {Mix,Point} from './model'

export type MixerConfig={sfx_duck?:boolean,presets?:string[],assist?:boolean,hz:number[],eqLimit:number,maxPoints:number,minimum:number,maximum:number}

export function levelAt(points:Point[],ms:number){
  if(!points.length)return 0
  const index=points.findIndex(p=>p.ms>=ms)
  if(index<0)return points[points.length-1].db
  if(index===0)return points[0].db
  const a=points[index-1],b=points[index]
  return a.db+(b.db-a.db)*(ms-a.ms)/(b.ms-a.ms)
}
export function putPoint(points:Point[],point:Point){
  return [...points.filter(p=>p.ms!==point.ms),point].sort((a,b)=>a.ms-b.ms)
}
export function fitsTimeline(mix:Mix,seconds:number){
  const end=seconds*1000
  return mix.tracks.every(t=>t.clips.every(c=>c.start+c.length<=end)&&!t.automation?.some(p=>p.ms>end))
}

export function schedule(param:AudioParam,points:Point[],position:number,time:number){
  param.setValueAtTime(10**(levelAt(points,position)/20),time)
  for(const p of points){
    if(p.ms>position)param.exponentialRampToValueAtTime(10**(p.db/20),time+(p.ms-position)/1000)
  }
}
