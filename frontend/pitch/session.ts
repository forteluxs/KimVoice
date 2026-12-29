import {MAX_CENTS,editNotes,type Changes,type Note,type Edit} from './model'

export function span(notes:Note[],anchor:Note,end:Note){
  const i=notes.indexOf(anchor),j=notes.indexOf(end)
  return notes.slice(Math.min(i,j),Math.max(i,j)+1)
}

export function region(notes:Note[],duration:number){
  return {start:Math.max(0,notes[0].start-.35),end:Math.min(duration,notes[notes.length-1].end+.35)}
}

export function transpose(base:Changes,group:Note[],delta:number){
  const offsets=group.map(n=>base[n.i]?.shift??0)
  const step=Math.max(-MAX_CENTS-Math.min(...offsets),Math.min(MAX_CENTS-Math.max(...offsets),Math.round(delta)))
  if(!step)return base
  return editNotes(base,group,n=>({shift:(base[n.i]?.shift??0)+step}))
}

export function patchGroup(base:Changes,group:Note[],patch:Partial<Edit>){
  return editNotes(base,group,()=>patch)
}

export type Timeline={past:Changes[],present:Changes,future:Changes[]}
export const empty:Timeline={past:[],present:{},future:[]}
export function record(before:Timeline,next:Changes):Timeline{
  if(next===before.present||JSON.stringify(next)===JSON.stringify(before.present))return before
  return {past:[...before.past.slice(-99),before.present],present:next,future:[]}
}
export function step(state:Timeline,redo:boolean):Timeline{
  const {past,present,future}=state
  if(redo)return future.length?{past:[...past,present],present:future[0],future:future.slice(1)}:state
  return past.length?{past:past.slice(0,-1),present:past[past.length-1],future:[present,...future]}:state
}
