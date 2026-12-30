import {expect,it} from 'vitest'
import {motionSource,recording,type Recording} from './selection'

const id='a'.repeat(32),take='b'.repeat(32),other='c'.repeat(32)
const job:Recording={id,kind:'post_mix',state:'done',title:'Demo.wav',payload:{},
  result:{mastering:{preset:'Warm'},lufs:-16}}
it('opens the exact stereo master independently of ACE history',()=>{
  expect(recording(job,{job:id})).toMatchObject({url:'/voice/api/files/'+id+'.wav',brand:'Demo',label:'Master · Warm · -16 LUFS · aaaaaaaa'})
  expect(motionSource({...job,kind:'pitch_master'})).toBe(true)
  expect(motionSource({...job,state:'cancelled'})).toBe(false)
  expect(motionSource({...job,kind:'render'})).toBe(false)
  expect(()=>recording(job,{job:id,before:true})).toThrow()
})
it('distinguishes Mix Assist input from the exported master',()=>{
  const assist={...job,kind:'post_assist',result:{...job.result,before:{lufs:-17}}}
  expect(recording(assist,{job:id,before:true})).toMatchObject({url:'/voice/api/post/comparisons/'+id,label:'Master · A · -17 LUFS · aaaaaaaa'})
  expect(recording(assist,{job:id}).label).toContain('B · Warm')
})
it('preserves ACE take metadata and never silently substitutes another take',()=>{
  const ace={...job,kind:'music',payload:{brand:'Demo',lyrics:'Text',bpm:108},result:{best:other,takes:[{id:take}]}}
  expect(recording(ace,{job:id,take})).toMatchObject({url:'/voice/api/files/'+take+'.wav',lyrics:'Text',bpm:108})
  expect(recording(ace,{job:id}).url).toContain(other)
  expect(()=>recording(ace,{job:id,take:id})).toThrow()
})
