export type Note={i:number,start:number,end:number,sung:number,cents:number,nearest:string,kind:string,confidence:number,stepCents?:number|null}
export type Analysis={asset:string,base:string,seconds:number,detector:string,rate:number,curve:(number|null)[],notes:Note[]}
export type Edit={shift:number,drift?:number,formant?:number}
export type Changes=Record<number,Edit>
export function adjust(current:Changes,i:number,cents:number):Changes{
  const shift=Math.round(Math.max(-200,Math.min(200,cents)))
  return editNote(current,i,{shift})
}
export function editNote(current:Changes,i:number,patch:Partial<Edit>):Changes{
  const next={...current}
  const value={...(current[i]??{shift:0}),...patch}
  if(value.shift||value.drift||value.formant)next[i]=value
  else delete next[i]
  return next
}
export function shifts(changes:Changes){
  return Object.entries(changes).map(([key,value])=>({i:Number(key),...value}))
}
export function trace(curve:Analysis['curve'],rate:number,scale:number,top:number,row:number){
  let path='',connected=false
  curve.forEach((m,i)=>{
    if(m===null||m<=0){connected=false;return}
    path+=(connected?'L':'M')+(i*scale/rate).toFixed(2)+' '+((top-m+.5)*row).toFixed(2)
    connected=true
  })
  return path
}
export function label(m:number){
  return ['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B'][(m%12+12)%12]+(Math.floor(m/12)-1)
}

export type Comparison={
  reference:string,base:string,trusted:boolean,ambiguous:boolean,
  pairs:{i:number,difference:number,confidence:number}[]
}
