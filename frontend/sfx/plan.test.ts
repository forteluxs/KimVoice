import {expect,it} from 'vitest'
import {plan,placement,presets,type Sound} from './plan'
import {insertEffect} from '../post/effects'
import {initial,track} from '../post/model'
import {activity} from './audio'

const sound=(id:string):Sound=>({id,name:id,group:'test',tags:[],duration:.2,duck:-3,sync:.1})
const events=[{start:0,text:'Brand'},{start:2,text:'Rp21.000'},{start:4,text:'CTA'}]
const bank=['pop-large-in','money-coin-drop','swish-soft','sting-playful-short','custom'].map(sound)
it('synchronizes the hit, preserves the opening and trims pre-roll',()=>{
  expect(placement(0,.1)).toEqual({start:0,offset:0})
  expect(placement(.05,.1)).toEqual({start:0,offset:.05})
  const hits=plan(events,6,bank,'food',true)
  expect(hits.map(h=>h.sound.id)).toEqual(['pop-large-in','swish-soft','money-coin-drop','swish-soft','sting-playful-short'])
  expect(hits[2].start).toBeCloseTo(1.9)
  expect(hits[1].db).toBeLessThan(hits[2].db)
  expect(plan(events,6,bank,'food',false)).toHaveLength(3)
})
it('respects manual choices, missing clips, mute and density',()=>{
  const cues=[events[0],{start:.3,text:'x'},{...events[1],effect:''},{...events[2],effect:'custom'}]
  expect(plan(cues,6,bank,'food',true).map(h=>h.sound.id)).toEqual(['pop-large-in','custom'])
  expect(()=>plan(events,6,[],'food',true)).toThrow()
  expect(presets).toHaveLength(7)
})
it('fits a 14 ms sound and never replaces a full track',()=>{
  const a={id:'a',name:'tap',duration:50}
  const tap={...sound('tap'),duration:.014,sync:.003}
  const clip=insertEffect(initial.mix,a,tap,1300)!.tracks[3].clips[0]
  expect(clip).toMatchObject({length:14,start:1297,offset:0})
  const full={...track('sfx'),clips:Array(64).fill(clip)}
  expect(insertEffect({...initial.mix,tracks:[full]},a,tap,0)?.index).toBe(1)
  expect(insertEffect({...initial.mix,tracks:Array(12).fill(full)},a,tap,0)).toBeUndefined()
  expect(insertEffect(initial.mix,a,tap,14999)!.tracks[3].clips[0].length).toBe(10)
})
it('uses either channel and smooths activity under effects',()=>{
  const audio={sampleRate:48000,length:1440,numberOfChannels:2,
    getChannelData:(i:number)=>new Float32Array(1440).fill(i,480,960)} as AudioBuffer
  const {levels}=activity(audio)
  expect(levels[1]).toBe(1)
  expect(levels[0]).toBeLessThan(levels[2])
  expect(levels[2]).toBeLessThan(1)
})
