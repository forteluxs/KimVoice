import {expect,it} from 'vitest'
import {empty,patchGroup,record,region,span,step,transpose} from './session'
import {draftKey,readDraft,serialize} from './draft'
import type {Analysis,Changes} from './model'

const notes=[2,5,8].map((i,j)=>({i,start:j,end:j+.5,nearest:'C4',sung:60,confidence:1,kind:'stable',cents:0}))
const analysis:Analysis={notes,asset:'a',base:'hash',curve:[],detector:'yin',rate:200,seconds:2.5}
it('orders reverse ranges and clamps the A/B window to clip bounds',()=>{
  expect(span(notes,notes[2],notes[0])).toEqual(notes)
  expect(region(notes,2.5)).toEqual({start:0,end:2.5})
  expect(region([notes[1]],2.5)).toEqual({start:.65,end:1.85})
})
it('stops the entire phrase at a boundary, preserving intervals and expression',()=>{
  const base={2:{shift:196,drift:.4},5:{shift:-193,formant:12}}
  const out=transpose(base,notes,20)
  expect(out).toEqual({2:{shift:200,drift:.4},5:{shift:-189,formant:12},8:{shift:4}})
  expect(transpose(base,notes,-20)[2].shift).toBe(189)
  expect(patchGroup(out,notes,{shift:0,drift:0,formant:0})).toEqual({})
  expect(base[2].shift).toBe(196)
})
it('keeps one entry per gesture and drops redo on a new branch',()=>{
  const drag=record(empty,transpose({},notes,11))
  const undo=step(drag,false)
  expect(undo.present).toEqual({})
  expect(step(undo,true)).toEqual(drag)
  expect(record(undo,{})).toBe(undo)
  expect(record(undo,transpose({},notes,7)).future).toEqual([])
  let h=empty
  for(let i=1;i<=110;i++)h=record(h,transpose({},notes,i))
  expect(h.past).toHaveLength(100)
})
it('binds the draft to an asset and analysis and round-trips note changes',()=>{
  const edits:Changes={2:{shift:0,drift:.5},5:{shift:-20,formant:12}}
  expect(readDraft(serialize(edits),analysis)).toEqual(edits)
  expect(draftKey(analysis)).not.toBe(draftKey({...analysis,base:'changed'}))
  expect(draftKey(analysis)).not.toBe(draftKey({...analysis,asset:'b'}))
})
it('rejects broken, duplicate, unknown and out-of-range edits',()=>{
  const row={i:2,shift:1}
  for(const rows of [[],[row,row],[{...row,i:9}],[{...row,shift:201}],[{...row,formant:.3}],[{...row,drift:-1}]]){
    expect(()=>readDraft(JSON.stringify(rows),analysis)).toThrow()
  }
  expect(()=>readDraft('bad',analysis)).toThrow()
})
