import type {Settings} from './music'
import {fullTake,track,type Mix,type Asset} from './model'
import timings from './render-times.json'

export type Preset=Pick<Settings,'style'|'bpm'|'mood'|'vocal'|'direction'>
export const genres:Record<string,Preset>={
  'Pop punk':{style:'Pop punk, palm-muted guitars, driving drums',mood:'Bright',bpm:152,vocal:'female',direction:'Punchy phrasing, gang vocals on the hook'},
  'Acoustic pop':{style:'Acoustic pop, fingerpicked guitar, brushed snare',mood:'Warm',bpm:94,vocal:'auto',direction:'Intimate, soft attacks, clear diction'},
  'Dangdut':{style:'Dangdut, kendang, suling, electric bass',mood:'Festive',bpm:118,vocal:'duet',direction:'Call and response, light melodic turns'},
  'Synth pop':{style:'Synth pop, analog bass and glassy keys',mood:'Dreamy',bpm:110,vocal:'male',direction:'Airy lead with layered harmonies'}
}
export function preset({style,bpm,mood,vocal,direction}:Settings):Preset{
  return {style,bpm,mood,vocal,direction}
}
export function savePreset(list:[string,Preset][],name:string,s:Settings):[string,Preset][]{
  return [[name,preset(s)],...list.filter(([key])=>key!==name).slice(0,19)]
}
export function renderSeconds(s:Settings,seconds:number,preview=false){
  const key=[preview?5:seconds,s.cores,s.eco?'eco':'full'].join('/')
  const time=timings[key as keyof typeof timings]
  return time?time*(preview?1:s.takes):null
}

export const sections=['Verse','Chorus','Bridge','Outro']
export function draft(topic:string,language:Settings['language'],seconds:number){
  const title=topic.trim().replace(/\s+/g,' ')
  if(!title)return ''
  const [verse,chorus,bridge,outro]=language==='id'?[
    'Di ujung gang terdengar nada\nKaki pun ikut menari',
    title+', nyalakan hari\nSatu langkah, kita bernyanyi',
    'Biar malam turun perlahan\nKetuk meja, sambung irama',
    title+', sekali lagi!'
  ]:[
    'A little tune rolls down the street\nMy shoes are tapping to the beat',
    title+', light up the day\nOne more step and we’re on our way',
    'When evening paints the windows blue\nI tap the table, you do too',
    title+', one more time!'
  ]
  const block=(i:number,line:string)=>'['+sections[i]+']\n'+line
  const parts=[block(1,chorus)]
  if(seconds>=30)parts.unshift(block(0,verse))
  if(seconds>=60)parts.push(block(2,bridge),block(1,chorus))
  return [...parts,block(3,outro)].join('\n\n')
}

// Master the selected take on its own. Never modify the open project or loop vocals.
export function masterTake(a:Asset,lufs:number,preset?:string):Mix|null{
  const seconds=[15,30,60].find(n=>n*1000===a.duration)
  if(!seconds)return null
  return {title:a.name.slice(0,150),seconds,lufs,duck:0,mastering:preset?{preset}:undefined,tracks:[
    {...track('music'),gain:0,clips:[fullTake(a)]}
  ]}
}
