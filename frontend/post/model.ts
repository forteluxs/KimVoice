export type Asset={backing?:{mix:string,vocal:string},id:string,name:string,duration:number,bpm?:number,score?:Score,vocal?:Vocal}
export type Note={lyric:string,reading?:string,midi:number,beats:number}
export type Score={notes:Note[],bpm:number,voice:string|null,language:string,vibrato:number}
export type Clip={asset:string,start:number,offset:number,length:number,attack:number,release:number,loop:boolean}
export type Role='vo'|'sing'|'music'|'sfx'
export type Point={ms:number,db:number}
export type Track={compress?:boolean,eq?:number[],automation?:Point[],role:Role,gain:number,pan:number,fx:boolean,mute:boolean,solo:boolean,clips:Clip[]}
export type Mix={sfx_duck?:number,mastering?:{preset:string,reference?:string|null}|null,title:string,seconds:number,tracks:Track[],duck:number,lufs:number}
export type Draft={mix:Mix,score:Score}
export const roles:Role[]=['sing','vo','music','sfx']
export const track=(role:Role):Track=>({role,gain:role==='music'?-8:0,pan:0,fx:false,mute:false,solo:false,clips:[]})
export const jingleMaster={preset:'Warm',lufs:-16} as const
export const initial:Draft={
  mix:{title:'Nada Kita',seconds:15,tracks:roles.map(track),duck:8,lufs:jingleMaster.lufs,mastering:{preset:jingleMaster.preset}},
  score:{notes:['Na','da','ki','ta'].map((lyric,i)=>({lyric,midi:[57,62,60,64][i],beats:i===3?1.5:1})),
    bpm:120,voice:null,language:'id',vibrato:24}}
export const clamp=(n:number,lo:number,hi:number)=>Math.max(lo,Math.min(hi,n))
export function fit(c:Clip,ms:number,source:number){
  const start=clamp(c.start,0,ms-10)
  const offset=clamp(c.offset,0,source-10)
  const length=clamp(c.length,10,Math.min(ms-start,c.loop?ms:source-offset))
  const attack=clamp(c.attack,0,length)
  return {...c,start,offset,length,attack,release:clamp(c.release,0,length-attack)}
}
export function place(a:Asset,start:number,ms:number,loop=false):Clip{
  return fit({asset:a.id,start,offset:0,length:loop?ms:a.duration,attack:5,release:loop?500:15,loop},ms,a.duration)
}
// A complete stereo take already includes its own attack and ending.
export function fullTake(a:Asset):Clip{
  return {...place(a,0,a.duration),attack:0,release:0}
}
export function split(c:Clip,at:number,source:number):Clip[]{
  const first=at-c.start
  if(first<10||first>c.length-10||first<c.attack||first>c.length-c.release)return [c]
  const offset=c.offset+first%(source-c.offset)
  // A loop restarts at the source offset. Avoid changing its period on a cut.
  if(c.loop && offset!==c.offset && c.length-first>source-offset)return [c]
  return [{...c,length:first,release:0},{...c,start:at,offset,length:c.length-first,attack:0}]
}
export function crossfade(a:Clip,b:Clip,ms:number){
  const overlap=Math.min(300,a.length-a.attack,b.length-b.release)
  if(overlap<=0||a.start+a.length-overlap+b.length>ms)return null
  return [{...a,release:overlap},{...b,start:a.start+a.length-overlap,attack:overlap}]
}
export type Settings={source:string|null,expression:string,harmony:number,correction:number,cleanup:boolean}
export type Vocal={settings:Settings,backing:string|null,rate:number,mae:number|null,detected:number,
  rows:{start:number,end:number,source_ms?:number[],cents?:number|null,voiced?:number}[]}
