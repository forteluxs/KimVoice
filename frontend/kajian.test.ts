import {expect,it} from 'vitest'
import {clip,synced,type TimedLine} from './kajian'

const line:TimedLine={start:1200,end:2350,text:'satu dua',words:[
  {start:1200,end:1600,text:'1',lang:'id',confidence:.7},
  {start:1800,end:2350,text:'2',lang:'id',confidence:.6}]}

it('retains corrected text and pauses in motion clips',()=>{
  expect(clip([line],0,0)?.cues).toEqual([{start:0,end:.4,text:'satu'},{start:.6,end:1.15,text:'dua'}])
  expect(synced({...line,timing:[[1200,1450],[1750,2350]]})[1].start).toBe(1750)
})
it('does not invent word boundaries or exceed motion limits',()=>{
  expect(synced({...line,text:'one'})).toEqual([])
  expect(clip([{...line,end:61201}],0,0)).toBeUndefined()
  expect(clip([{...line,end:1699}],0,0)).toBeUndefined()
})
