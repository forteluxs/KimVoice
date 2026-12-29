import {MAX_EDITS,MAX_CENTS} from './model'
import {shifts,type Changes,type Analysis} from './model'

export const draftKey=(a:Analysis)=>'kimvoice:pitch:1:'+a.asset+':'+a.base

export function readDraft(raw:string,a:Analysis):Changes{
  const rows=JSON.parse(raw)
  if(!Array.isArray(rows)||!rows.length||rows.length>MAX_EDITS)throw Error('size')
  const notes=new Set(a.notes.map(n=>n.i))
  const changes:Changes={}
  for(const {i,shift,formant=0,drift=0} of rows){
    if(!notes.has(i)||changes[i]||!Number.isInteger(shift)||Math.abs(shift)>MAX_CENTS||
      !Number.isInteger(formant)||Math.abs(formant)>MAX_CENTS||!Number.isFinite(drift)||drift<0||drift>1||
      !(shift||drift||formant))throw Error('edit')
    changes[i]={shift,...(formant?{formant}:{}),...(drift?{drift}:{})}
  }
  return changes
}
export const serialize=(changes:Changes)=>JSON.stringify(shifts(changes))
