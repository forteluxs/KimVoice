import {describe,expect,it} from 'vitest'
import {analyze,indexAt,move,storyboard} from './story'

const score={period:.5,offset:.1,wave:[]}
describe('motion timeline',()=>{
  it('tracks regular onsets and has a deterministic silent fallback',()=>{
    const samples=new Float32Array(4000)
    expect(analyze(samples,1000).period).toBe(.5)
    for(let i=100;i<4000;i+=500)samples[i]=1
    expect(analyze(samples,1000)).toMatchObject({period:.5,offset:.1})
  })
  it('snaps lines and switches at the exact cut',()=>{
    const rows=storyboard('Hi\n\nGo','Brand',4,score)
    expect(rows[1].start).toBe(2.1)
    expect(indexAt(rows,2.09)).toBe(0)
    expect(indexAt(rows,2.1)).toBe(1)
    expect(indexAt(rows,4)).toBe(1)
  })
  it('keeps text when cuts cannot fit and supplies brand for instrumentals',()=>{
    expect(storyboard('a\nb\nc','',.5,score)).toEqual([{start:0,text:'a b c'}])
    expect(storyboard('','Brand',6,score).map(c=>c.text)).toEqual(['Brand','Brand'])
  })
  it('keeps edits within neighbors without mutating original',()=>{
    const rows=storyboard('a\nb\nc','',6,score)
    expect(move(rows,0,4,6)).toBe(rows)
    expect(move(rows,1,NaN,6)).toBe(rows)
    expect(move(rows,1,-1,6)[1].start).toBe(.2)
    expect(move(rows,1,10,6)[1].start).toBeCloseTo(rows[2].start-.2)
    expect(rows[1].start).toBe(2.1)
  })
})
