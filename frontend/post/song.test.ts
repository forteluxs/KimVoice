import {it,expect} from 'vitest'
import {initial,jingleMaster} from './model'
import {defaults,request} from './music'
import {draft,renderSeconds,masterTake,savePreset} from './song'
import {fraction,lrc,lyricLines} from '../motion/karaoke'

it('applies direction only to the sung prompt, leaving settings and lyrics intact',()=>{
  const s={...defaults,direction:'Gentle'}
  expect(request(s,15,false).style).toBe(defaults.style+', Gentle')
  expect(request(s,15,false)).not.toHaveProperty('direction')
  expect(request({...s,mode:'instrumental'},15,false).style).toBe(defaults.style)
  expect(request(s,15,false).lyrics).toBe(s.lyrics)
  expect(s.style).toBe(defaults.style)
})
it('uses longer forms for longer songs, hides tags and keeps bracketed lyrics',()=>{
  expect(draft('','id',15)).toBe('')
  expect(draft('Laut','id',15)).not.toContain('[Verse]')
  expect(draft('Sea','en',30)).toContain('[Verse]')
  expect(draft('Sea','en',60)).toContain('[Bridge]')
  expect(lyricLines('[Verse 2]\n[Chorus] This\n[Keep me]')).toEqual(['This','[Keep me]'])
})
it('updates a named preset without storing lyrics or brand',()=>{
  const rows=savePreset(savePreset([],'A',defaults),'A',{...defaults,bpm:130})
  expect(rows).toHaveLength(1)
  expect(rows[0][1].bpm).toBe(130)
  expect(rows[0][1]).not.toHaveProperty('lyrics')
  expect(rows[0][1]).not.toHaveProperty('brand')
})
it('estimates one preview and all requested takes',()=>{
  const s={...defaults,takes:3}
  expect(renderSeconds(s,15,true)).toBe(165)
  expect(renderSeconds(s,15)).toBe(1365)
})
it('masters a whole take at unity without filling a short preview with silence',()=>{
  const a={name:'song',duration:15000,id:'take'}
  expect(masterTake({...a,duration:5000},-16)).toBeNull()
  expect(masterTake(a,-14)).toMatchObject({seconds:15,lufs:-14,duck:0,tracks:[{gain:0,fx:false,pan:0,clips:[{asset:'take',length:15000,loop:false,attack:0,release:0}]}]})
})
it('uses edited cues for karaoke and LRC timestamps, including minute rollover',()=>{
  expect(lrc([{start:59.999,text:'a\nb'}])).toBe('[01:00.00]a b\n')
  expect(fraction(1,3,2)).toBe(.5)
  expect(fraction(1,3,4)).toBe(1)
})

it('defaults new jingles and independent full ACE takes to Warm at -16 LUFS',()=>{
  expect(initial.mix).toMatchObject({mastering:{preset:'Warm'},lufs:-16})
  for(const seconds of [15,30,60]){
    const a={name:'ACE',duration:seconds*1000,id:'original'}
    const warm=masterTake(a,jingleMaster.lufs,jingleMaster.preset)!
    expect(warm.mastering).toEqual({preset:'Warm'})
    expect(warm.lufs).toBe(-16)
    expect(warm.duck).toBe(0)
    expect(warm.tracks).toHaveLength(1)
    expect(warm.tracks[0]).toMatchObject({role:'music',fx:false,gain:0,pan:0,
      clips:[{asset:'original',length:a.duration,start:0,offset:0,loop:false,attack:0,release:0}]})
    expect(masterTake(a,-14)?.mastering).toBeUndefined()
  }
})
