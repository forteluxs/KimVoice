import {describe,expect,it} from 'vitest'
import {place,fit,crossfade,split} from './model'
const a={id:'a',duration:2000,name:'A'}
describe('Jingle timeline',()=>{
  it('fits edits to source and project bounds',()=>{
    const c=place(a,14000,15000)
    expect(c.length).toBe(1000)
    expect(fit({...c,offset:1900},15000,a.duration).length).toBe(100)
    expect(place(a,1000,15000,true).length).toBe(14000)
  })
  it('retains source time at the split and respects existing fades',()=>{
    const c=place(a,500,15000)
    const [l,r]=split(c,1300,a.duration)
    expect(l.length+r.length).toBe(2000)
    expect(r.offset).toBe(800)
    expect(split(c,2490,a.duration)).toEqual([c])
  })
  it('crossfades adjacent clips with equal overlap',()=>{
    const c=place(a,0,15000)
    const [l,r]=crossfade(c,c,15000)!
    expect(l.release).toBe(r.attack)
    expect(r.start+l.release).toBe(2000)
    expect(crossfade(c,c,2500)).toBeNull()
  })
})
