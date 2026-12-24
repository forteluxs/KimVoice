import type {Scene, Track} from './model'

export type Levels = Pick<Scene,'gain'|'pause'|'trim_start'|'trim_end'>
type Changes = Record<number,Levels>
type History = {past:Changes[], present:Changes, future:Changes[]}
export const clean:History={past:[],present:{},future:[]}
type Action = 'undo'|'redo'|'reset'|{index:number,original:Levels,next:Levels}

export function history(state:History, action:Action):History {
  const {past,present,future}=state
  if(action==='reset')return clean
  if(action==='undo')return past.length?{past:past.slice(0,-1),present:past.at(-1)!,future:[present,...future]}:state
  if(action==='redo')return future.length?{past:[...past,present],present:future[0],future:future.slice(1)}:state
  const {index,original,next}=action
  const updated={...present}
  if((Object.keys(next) as (keyof Levels)[]).every(k=>original[k]===next[k]))delete updated[index]
  else updated[index]=next
  return {past:[...past.slice(-49),present],present:updated,future:[]}
}

export function levels({gain,trim_start,trim_end,pause}:Scene):Levels {
  return {gain,trim_start,trim_end,pause}
}

export function position(tracks:Track[],ms:number){
  let low=0, high=tracks.length
  while(low<high){
    const mid=Math.floor((low+high)/2)
    if(tracks[mid].start<=ms)low=mid+1
    else high=mid
  }
  return Math.max(0,low-1)
}

export function invalid(track:Track,x:Levels){
  return track.raw_ms===undefined||x.trim_start+x.trim_end>track.raw_ms-10||
    ![x.trim_start,x.trim_end,x.pause??0].every(n=>Number.isInteger(n)&&n>=0&&n<=15000)||
    !Number.isFinite(x.gain)||x.gain < -24||x.gain>6
}
