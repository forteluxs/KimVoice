import {initial,roles,type Draft} from './model'

export const key='kimvoice.post.v1'
export const versionsKey=key+'.versions'
export type Version={id?:string,date:string,draft:Draft}
type Store=Pick<Storage,'getItem'|'setItem'>
const finite=Number.isFinite

// Check the shape before rendering. In-progress drafts may still have blank lyrics or titles.
export function validDraft(value:unknown):value is Draft{
  const {mix,score}=(value??{}) as Draft
  return !!mix&&(mix.mastering==null||typeof mix.mastering.preset==='string'&&
    (mix.mastering.reference==null||typeof mix.mastering.reference==='string'))&&typeof mix.title==='string'&&[15,30,60].includes(mix.seconds)&&
    (mix.sfx_duck===undefined||finite(mix.sfx_duck)&&mix.sfx_duck>=0&&mix.sfx_duck<=24)&&
    finite(mix.duck)&&finite(mix.lufs)&&Array.isArray(mix.tracks)&&mix.tracks.length>0&&mix.tracks.length<=12&&
    mix.tracks.every(tr=>tr&&(tr.compress===undefined||typeof tr.compress==="boolean")&&roles.includes(tr.role)&&finite(tr.gain)&&finite(tr.pan)&&
      (tr.eq===undefined||Array.isArray(tr.eq)&&tr.eq.length===3&&tr.eq.every(finite))&&
      (tr.automation===undefined||Array.isArray(tr.automation)&&tr.automation.every(p=>p&&finite(p.ms)&&finite(p.db)))&&
      Array.isArray(tr.clips)&&tr.clips.every(c=>c&&typeof c.asset==='string'&&
        [c.start,c.offset,c.length,c.attack,c.release].every(finite)&&c.length>0))&&
    !!score&&finite(score.bpm)&&Array.isArray(score.notes)&&score.notes.length>0&&score.notes.every(n=>n&&
      typeof n.lyric==='string'&&(n.reading===undefined||typeof n.reading==='string')&&finite(n.midi)&&finite(n.beats))
}

function parse(raw:string|null):unknown{
  try{return raw===null?null:JSON.parse(raw)}catch{return null}
}
export function openDraft(raw:string|null){
  const data=parse(raw)
  if(validDraft(data))return {draft:data,damaged:false}
  return {draft:initial,damaged:raw!==null}
}
export function readVersions(raw:string|null){
  const items=parse(raw)
  const versions:Version[]=Array.isArray(items)?items.filter(v=>v&&typeof v.date==='string'&&validDraft(v.draft)):[]
  return {versions,damaged:raw!==null&&(!Array.isArray(items)||versions.length!==items.length)}
}

export function writeDraft(store:Store,base:string|null,draft:Draft,repair=false){
  const current=store.getItem(key)
  const raw=JSON.stringify(draft)
  if(current===raw)return raw
  if(current!==base)return undefined
  if(current!==null&&openDraft(current).damaged){
    if(!repair)return undefined
    store.setItem(key+'.backup.'+crypto.randomUUID(),current)
  }
  store.setItem(key,raw)
  return raw
}

export function addVersion(store:Store,draft:Draft){
  const raw=store.getItem(versionsKey)
  const {versions,damaged}=readVersions(raw)
  if(damaged&&raw!==null)store.setItem(versionsKey+'.backup.'+crypto.randomUUID(),raw)
  const entry={id:crypto.randomUUID(),date:new Date().toLocaleString(),draft}
  const next=[entry,...versions].slice(0,20)
  store.setItem(versionsKey,JSON.stringify(next))
  return next
}
