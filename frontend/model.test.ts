import cases from "./segmentation.json"
import {expect,it} from 'vitest'
import {scene,quickProject,split,fromVideo,toVideo,type Render} from './model'
it('keeps punctuation and speaker, leaves decimal numbers intact',()=>{
  const parts=split(scene('Halo, apa kabar? 12.34.\nBaik!','voice'),true)
  expect(parts.map(p=>p.text)).toEqual(['Halo,','apa kabar?','12.34.','Baik!'])
  expect(parts[2].paragraph).toBe(true)
  expect(parts[3].voice).toBe('voice')
})
it('exports chapter-relative timecodes and original text',()=>{
  const video={title:'T',chapters:['A','B'].map(title=>({title,cues:[{text:title}]}))}
  const project=fromVideo(video)
  const result={timeline:[0,1].map(index=>({index,start:index*2000,end:index*2000+1500,gap:500}))}
  const spec=toVideo({payload:{project},result} as Render)
  expect(spec.chapters[1].cues[0]).toMatchObject({start:0,end:1500,text:'B'})
  expect(spec.chapters[0].duration).toBe(2000)
})
it('keeps storyboard notes and does not export local audio identifiers',()=>{
  const chapter={title:'One',rule:'Respect',cues:[{text:'Hi',voice:'Calm',visual:'Sky'}]}
  const project=fromVideo({title:'T',chapters:[chapter]})
  const result={timeline:[{index:0,start:0,end:1000,gap:0}]}
  const spec=toVideo({id:'private',payload:{project},result} as Render)
  expect(spec).not.toHaveProperty('audio_job')
  expect(spec.chapters[0]).toMatchObject(chapter)
})
it('keeps Indonesian titles and quotes together while splitting narration',()=>{
  const parts=split(scene('Dr. Ali berkata, “Umur 40 tahun?” Ya. QS. Al-Hadid ayat 10.'),false)
  expect(parts.map(x=>x.text)).toEqual(['Dr. Ali berkata, “Umur 40 tahun?”','Ya.','QS. Al-Hadid ayat 10.'])
})
it('does not silently discard a handwritten pronunciation',()=>{
  const s={...scene('Satu. Dua.'),reading:'Satu lalu dua.'}
  expect(split(s,true)).toEqual([s])
})
it('splits narration cues and preserves the original punctuation',()=>{
  const parts=split(scene('Dengar: ada harapan—selalu… Benarkah? Ya!'),false)
  expect(parts.map(x=>x.text)).toEqual(['Dengar:', 'ada harapan—', 'selalu…','Benarkah?', 'Ya!'])
})

it('shares sentence boundaries with the v1 speech endpoint',()=>{
  for(const [text,expected] of cases){
    expect(split(scene(text as string),false).map(s=>s.text)).toEqual(expected)
  }
})
it('preserves the language when splitting Arabic questions and commas',()=>{
  const parts=split({...scene('أهلاً، كيف حالك؟ بخير.'),language:'ar'},true)
  expect(parts.map(s=>s.text)).toEqual(['أهلاً،','كيف حالك؟','بخير.'])
  expect(parts.every(s=>s.language==='ar')).toBe(true)
})

it('carries quick speech settings into each segment without changing the script',()=>{
  const p=quickProject('كيف حالك؟ بخير.','ar',true,'voice')
  expect(p).toMatchObject({language:'ar',natural:true,title:'كيف حالك؟ بخير.'})
  expect(p.scenes.map(s=>s.voice)).toEqual(['voice','voice'])
  expect(p.scenes.map(s=>s.text)).toEqual(['كيف حالك؟','بخير.'])
  expect(quickProject('Hello','en',false,null).scenes[0].voice).toBeNull()
})
