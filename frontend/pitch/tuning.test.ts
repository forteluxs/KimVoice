import {expect,it} from 'vitest'
import {adjust,editNote,shifts,type Note} from './model'
import {detect,propose} from './tuning'

const note:Note={i:8,start:3.095,end:3.305,sung:64.18,cents:18.3,nearest:'E4',confidence:.87,kind:'stable',stepCents:-18.4}
it('applies a bounded partial correction to an untouched stable note',()=>{
  expect(propose([note],{},null,50,15)).toEqual({8:{shift:-9}})
  expect(propose([note],{},null,0,15)).toEqual({})
  expect(propose([note],{},null,100,20)).toEqual({})
  expect(propose([note],{8:{shift:2}},null,100,15)).toEqual({})
})
it('leaves slides, vibrato, uncertain notes and internal jumps alone',()=>{
  for(const patch of [{kind:'glide'},{kind:'vibrato'},{confidence:.5},{stepCents:25},{stepCents:null},{end:3.13}]){
    expect(propose([{...note,...patch}],{},null,100,5)).toEqual({})
  }
})
it('selects the closest allowed scale degree across octave boundaries',()=>{
  const n={...note,sung:59.4,cents:40}
  expect(propose([n],{},{root:0,mode:'minor'},50,15)).toEqual({8:{shift:30}})
  expect(propose([n],{},{root:0,mode:'major'},50,15)).toEqual({8:{shift:-20}})
})
it('declines a key for a single note and recovers major and minor profiles',()=>{
  expect(detect([note])).toBeNull()
  for(const mode of ['major','minor']){
    const weights=mode==='major'?[6,0,2,0,4,3,0,5,0,3,0,2]:[6,0,3,5,0,3,0,5,3,0,3,0]
    const sample=weights.map((end,i)=>({...note,i,start:0,end,sung:62+i}))
    expect(detect(sample)?.best).toMatchObject({root:2,mode})
  }
})
it('retains expression during pitch changes and clears a fully reset note',()=>{
  const c=editNote({},8,{drift:.5,formant:-80})
  expect(shifts(adjust(c,8,-9))).toEqual([{i:8,shift:-9,drift:.5,formant:-80}])
  expect(editNote(c,8,{drift:0,formant:0})).toEqual({})
})
it('uses reference deltas instead of scale targets and preserves manual changes',()=>{
  const guide={reference:'ref',base:'base',trusted:true,ambiguous:false,
    pairs:[{i:8,difference:-36,confidence:1}]}
  expect(propose([note],{},null,50,15,guide)).toEqual({8:{shift:18}})
  expect(propose([note],{8:{shift:2}},null,50,15,guide)).toEqual({})
  expect(propose([note],{},null,50,15,{...guide,trusted:false})).toEqual({})
  expect(propose([note],{},null,50,15,{...guide,pairs:[]})).toEqual({})
  guide.pairs[0].difference=61
  expect(propose([note],{},null,100,15,guide)).toEqual({})
})
