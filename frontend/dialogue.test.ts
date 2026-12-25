import {expect,it} from 'vitest'
import {parseDialogue,assignCast,dialogueDraft,matchVoice,toneLabel} from './dialogue'
import type {Voice} from './model'

const id=(local:string)=>local
const en=(_:string,english:string)=>english
const voice:Voice={id:'1',revision:1,name:'Bimo',transcript:'',design:'',adapter:null}

it('maps repeated roles and strips directions from subtitles',()=>{
  const turns=parseDialogue('[Bimo | penasaran]\r\nKenapa?\n[Wirya | gentle] Karena\nini penting.\n[bimo|gembira] Oh!',id)
  expect(turns.map(x=>x.tone)).toEqual(['curious','gentle','happy'])
  expect(turns[1].text).toBe('Karena ini penting.')
  expect(()=>assignCast(turns,new Map())).toThrow('Bimo')
  const scenes=assignCast(turns,new Map([['Bimo','1'],['Wirya','2']]))
  expect(scenes.map(x=>x.voice)).toEqual(['1','2','1'])
  expect(scenes.map(x=>x.text)).toEqual(['Kenapa?','Karena ini penting.','Oh!'])
})
it('avoids ambiguous and archived profiles',()=>{
  expect(matchVoice('bimo',[voice])).toBe('1')
  expect(matchVoice('Bimo',[voice,voice])).toBe('')
  expect(matchVoice('Bimo',[{...voice,archived:true}])).toBe('')
})
it('rejects malformed headers, missing turns, and oversize segments',()=>{
  for(const value of ['untagged','[A]','[A|] test','[A] \n[B] x','[A|oops] x','[A] '+'z'.repeat(2001)])
    expect(()=>parseDialogue(value,en)).toThrow()
})
it('builds a bilingual Q&A without inventing answers',()=>{
  for(const t of [id,en]){
    const turns=parseDialogue(dialogueDraft('Kenapa?','Ada alasan.',t),t)
    expect(turns.map(x=>x.tone)).toEqual(['curious','gentle','happy'])
    expect(turns[0].speaker).toBe(turns[2].speaker)
    expect(turns[1].text).toBe('Ada alasan.')
    expect(parseDialogue('[A] test',t)[0].tone).toBe('auto')
  }
  expect(dialogueDraft('Why?','',en)).toBe('')
  expect(toneLabel('sad',id)).toBe('Sedih')
})
