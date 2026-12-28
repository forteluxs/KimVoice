import {it,expect} from 'vitest'
import type {Job} from '../model'
import {duration,progressLabel,type LiveMusic} from './progress'

const job:Job={id:'123',kind:'music',state:'running',title:'Test',total:200,progress:100,created:''}
const id=(s:string)=>s
const en=(_:string,s:string)=>s
const data:LiveMusic={stage:'inference',take:2,attempt:1,cores:2,steps:8,eta:30,previous_error:null}

it('uses worker phases before the first frames of each take',()=>{
  expect(progressLabel(job,id,data)).toBe('Take 2/2 · Menyusun musik')
  expect(progressLabel(job,en,{...data,stage:'loading'})).toContain('Loading model')
  expect(progressLabel(job,en,{...data,stage:'streaming'})).toContain('Receiving audio')
  expect(progressLabel(job,en,{...data,stage:'finishing'})).toContain('Checking audio')
  expect(progressLabel(job,id)).toBe('Menyiapkan render')
  expect(duration(902)).toBe('15m 02s')
})

it('keeps queue states authoritative over late measurements',()=>{
  expect(progressLabel({...job,state:'queued'},en,data)).toBe('Queued')
  expect(progressLabel({...job,state:'stopping'},en,data)).toBe('Stopping')
  expect(progressLabel({...job,kind:'sing'},en)).toBe('Running')
})
