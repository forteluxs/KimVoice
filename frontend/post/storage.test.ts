import {expect,it} from 'vitest'
import {initial} from './model'
import {addVersion,key,openDraft,readVersions,versionsKey,writeDraft} from './storage'

function memory(){
  const data=new Map<string,string>()
  return {data,getItem:(k:string)=>data.get(k)??null,setItem:(k:string,v:string)=>{data.set(k,v)}}
}
const another={...initial,mix:{...initial.mix,title:'Other tab'}}
it('preserves legacy drafts and version lists without IDs',()=>{
  expect(openDraft(JSON.stringify(initial))).toEqual({draft:initial,damaged:false})
  const old=[{date:'old',draft:initial}]
  expect(readVersions(JSON.stringify(old))).toEqual({versions:old,damaged:false})
})
it('prevents stale writes and merges independent snapshots',()=>{
  const store=memory()
  const first=writeDraft(store,null,initial)
  addVersion(store,initial)
  expect(writeDraft(store,null,another)).toBeUndefined()
  expect(store.getItem(key)).toBe(first)
  const all=addVersion(store,another)
  expect(all.map(v=>v.draft)).toEqual([another,initial])
  expect(all[0].id).not.toBe(all[1].id)
  expect(writeDraft(store,first!,another)).toBe(JSON.stringify(another))
  expect(readVersions(store.getItem(versionsKey)).versions).toEqual(all)
})
it('only replaces a damaged draft after preserving the exact original',()=>{
  for(const raw of ['{','null','{"mix":{"title":"bad"}}',JSON.stringify({...initial,score:{notes:[]}})]){
    const store=memory()
    store.setItem(key,raw)
    expect(openDraft(raw).damaged).toBe(true)
    expect(writeDraft(store,raw,initial)).toBeUndefined()
    expect(store.getItem(key)).toBe(raw)
    writeDraft(store,raw,initial,true)
    expect(store.getItem(key)).toBe(JSON.stringify(initial))
    expect(Array.from(store.data.values())).toContain(raw)
  }
})
it('keeps valid snapshots and backs up a partially broken history',()=>{
  const store=memory()
  const raw=JSON.stringify([{date:'old',draft:initial},{draft:{}}])
  store.setItem(versionsKey,raw)
  expect(readVersions(raw).damaged).toBe(true)
  expect(addVersion(store,another)).toHaveLength(2)
  expect(Array.from(store.data.values())).toContain(raw)
})
it('does not discard a damaged draft on quota failure',()=>{
  const store=memory()
  store.setItem(key,'bad')
  store.setItem=()=>{throw Error('quota')}
  expect(()=>writeDraft(store,'bad',initial,true)).toThrow()
  expect(store.getItem(key)).toBe('bad')
})

it('keeps existing project targets, references and legacy static mastering',()=>{
  for(const mastering of [undefined,null,{preset:'Punchy',reference:'saved'}]){
    const draft={...initial,mix:{...initial.mix,lufs:-13,mastering}}
    expect(openDraft(JSON.stringify(draft)).draft.mix).toEqual(draft.mix)
  }
})
