export type Note={i:number,start:number,end:number,sung:number,cents:number,nearest:string,kind:string,confidence:number,stepCents?:number|null}
export type Analysis={asset:string,base:string,seconds:number,detector:string,rate:number,curve:(number|null)[],notes:Note[]}
export type Edit={shift:number,drift?:number,formant?:number}
export type Changes=Record<number,Edit>
export const MAX_CENTS=200,MAX_EDITS=512
export function adjust(current:Changes,i:number,cents:number):Changes{
  return editNote(current,i,{shift:cents})
}
export function editNote(current:Changes,i:number,patch:Partial<Edit>):Changes{
  return editNotes(current,[{i}],()=>patch)
}
export function editNotes<T extends {i:number}>(current:Changes,notes:T[],patch:(n:T)=>Partial<Edit>):Changes{
  const next={...current}
  for(const n of notes){
    const value={...(current[n.i]??{shift:0}),...patch(n)}
    value.shift=Math.round(Math.max(-MAX_CENTS,Math.min(MAX_CENTS,value.shift)))
    if(value.shift||value.drift||value.formant)next[n.i]=value
    else delete next[n.i]
  }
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
