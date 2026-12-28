import {expect,it} from 'vitest'
import {adjust,shifts,label,trace} from './model'

it('bounds cents and only sends modified notes',()=>{
  const old=adjust({},7,12.8)
  const next=adjust(adjust(old,8,-220),7,0)
  expect(shifts(next)).toEqual([{i:8,shift:-200}])
  expect(shifts(old)).toEqual([{i:7,shift:13}])
  expect(adjust({},2,300)[2].shift).toBe(200)
})
it('breaks the pitch trace at unvoiced frames and labels MIDI notes',()=>{
  expect(label(64)).toBe('E4')
  expect(trace([64,65,null,64],200,100,65,20)).toBe('M0.00 30.00L0.50 10.00M1.50 30.00')
})
