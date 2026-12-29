import {it,expect} from 'vitest'
import {request,defaults,insertMusic,musicHistory} from './music'
import {initial,track} from './model'

it('keeps lyrics intact and splits spelling pairs',()=>{
  const req=request({...defaults,takes:3},60,true)
  expect(req.takes).toBe(1)
  expect(req.diction).toEqual({KimVoice:'Kim vois'})
  expect(req.lyrics).toBe(defaults.lyrics)
  expect(()=>request({...defaults,spelling:'broken'},30,false)).toThrow()
  expect(request({...defaults,mode:'instrumental'},15,false).lyrics).toBe('')
})
it('avoids overlapping existing music or trimming an automatic insert',()=>{
  const a={id:'a',name:'test',duration:15000}
  const result=insertMusic(initial.mix,a)!
  expect(result.tracks[result.index].clips[0]).toMatchObject({length:15000,attack:0,release:0,loop:false})
  expect(insertMusic({...initial.mix,tracks:result.tracks},a)).toBeNull()
  expect(insertMusic(initial.mix,{...a,duration:30000})).toBeNull()
  expect(insertMusic({...initial.mix,tracks:[track('vo')]},a)?.index).toBe(1)
})

it('keeps ACE renders separate from conversions and legacy vocals',()=>{
  const jobs=['music_swap','vocal','sing','music'].map(kind=>({kind,state:'done'}))
  jobs.push({kind:'music',state:'failed'})
  expect(musicHistory(jobs,false)).toEqual([jobs[3]])
  expect(musicHistory(jobs,true)).toEqual([jobs[0]])
})
