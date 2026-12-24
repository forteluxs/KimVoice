import {expect,it} from 'vitest'
import {clean,history,invalid,levels,position} from './mix'
import {scene} from './model'

const original=levels(scene())
const track={index:3,start:0,end:830,gap:170,raw_ms:1000}
it('tracks selection through gaps and single-segment renders',()=>{
  const tracks=[track,{...track,index:4,start:1000,end:1820}]
  expect([0,910,1000,1820].map(ms=>position(tracks,ms))).toEqual([0,0,1,1])
  expect(position([track],100)).toBe(0)
})
it('supports undo across segments and clears redo when branching',()=>{
  const action={index:3,original,next:{...original,pause:0}}
  const a=history(clean,action)
  const b=history(a,{...action,index:4})
  expect(history(b,'undo').present).toEqual(a.present)
  expect(history(history(b,'undo'),'redo').present).toEqual(b.present)
  const restored=history(history(b,'undo'),{...action,next:original})
  expect(restored.future).toHaveLength(0)
  expect(restored.present).toEqual({})
})
it('uses the raw length, not the processed timeline length',()=>{
  expect(invalid(track,{...original,trim_start:990})).toBe(false)
  expect(invalid(track,{...original,trim_start:990,trim_end:1})).toBe(true)
  expect(invalid(track,{...original,pause:15001})).toBe(true)
})
