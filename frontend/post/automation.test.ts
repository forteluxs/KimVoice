import {it,expect,vi} from 'vitest'
import {levelAt,putPoint,schedule,fitsTimeline} from './automation'
import {initial,track} from './model'

const points=[{ms:500,db:-12},{ms:1500,db:0}]
it('interpolates in dB and holds the first and last values',()=>{
  expect(levelAt([],500)).toBe(0)
  expect([0,500,999,1000,1250,1500,1999].map(ms=>levelAt(points,ms))).toEqual([-12,-12,-6.012,-6,-3,0,0])
})
it('inserts ordered points and replaces an existing point without mutating the draft',()=>{
  const added=putPoint(points,{ms:1000,db:-1})
  expect(putPoint(added,{ms:1000,db:-3})).toEqual([points[0],{ms:1000,db:-3},points[1]])
  expect(points.length).toBe(2)
})
it('resumes playback halfway through the dB ramp',()=>{
  const gain={setValueAtTime:vi.fn(),exponentialRampToValueAtTime:vi.fn()}
  schedule(gain as unknown as AudioParam,points,1000,4)
  expect(gain.setValueAtTime).toHaveBeenCalledWith(10**(-6/20),4)
  expect(gain.exponentialRampToValueAtTime.mock.calls).toEqual([[1,4.5]])
})
it('prevents shortening the timeline past automation on an empty track',()=>{
  const mix={...initial.mix,tracks:[{...track('vo'),automation:[{ms:30000,db:0}]}]}
  expect(fitsTimeline(mix,15)).toBe(false)
  expect(fitsTimeline(mix,30)).toBe(true)
  expect(fitsTimeline(initial.mix,15)).toBe(true)
})
