import {scene,type Scene,type Translate,type Voice} from './model'
import tones from './tones.json'

const fold=(s:string)=>s.trim().normalize('NFC').toLowerCase()
const aliases=new Map(Object.entries(tones).flatMap(([key,names])=>
  [key,...names].map(name=>[fold(name),key] as const)))

export const toneLabel=(key:string,t:Translate)=>{
  const names=tones[key as keyof typeof tones]
  return names?t(names[0],names[1]):key
}

export type Turn={speaker:string,tone:string,text:string}
export function parseDialogue(script:string,t:Translate):Turn[]{
  const turns:Turn[]=[]
  const names=new Map<string,string>()
  const lines=script.split(/\r?\n/)
  for(const [i,raw] of lines.entries()){
    const line=raw.trim()
    if(!line)continue
    const error=(msg:string)=>new Error(t('Baris ','Line ')+(i+1)+' · '+msg)
    if(line.startsWith('[')){
      const match=line.match(/^\[([^\[\]|]+)(?:\|([^\[\]|]+))?\]\s*(.*)$/u)
      const role=match?.[1].trim()
      if(!match||!role||role.length>150)throw error(t('Gunakan [Nama | ekspresi]','Use [Name | expression]'))
      if(turns.at(-1)?.text==='')throw error(t('Isi dialog sebelumnya','Previous turn is empty'))
      const tone=aliases.get(fold(match[2]??'auto'))
      if(!tone)throw error(t('Ekspresi tidak dikenal','Unknown expression'))
      const speaker=names.get(fold(role))??role
      names.set(fold(role),speaker)
      turns.push({speaker,tone,text:match[3].trim()})
    }else{
      const last=turns.at(-1)
      if(!last)throw error(t('Awali dengan [Nama]','Start with [Name]'))
      last.text=[last.text,line].filter(Boolean).join(' ')
    }
    if(turns.length>2000||turns.at(-1)!.text.length>2000)
      throw error(t('Maksimal 2000 segmen dan 2000 karakter per segmen','Limit of 2000 turns and 2000 characters per turn'))
  }
  if(!turns.length||!turns.at(-1)?.text)throw new Error(t('Lengkapi dialog','Complete the dialogue'))
  return turns
}

export function matchVoice(name:string,voices:Voice[]){
  const matches=voices.filter(v=>!v.archived&&fold(v.name)===fold(name))
  return matches.length===1?matches[0].id:''
}

export function assignCast(turns:Turn[],cast:Map<string,string>):Scene[]{
  return turns.map(({speaker,tone,text})=>{
    const voice=cast.get(speaker)
    if(!voice)throw new Error(speaker)
    return {...scene(text,voice),speaker,tone}
  })
}

export function dialogueDraft(question:string,answer:string,t:Translate){
  const q=question.trim().replace(/\s+/g,' ').replace(/[.?!]+$/,'')
  const a=answer.trim().replace(/\s+/g,' ')
  if(!q||!a)return ''
  const who=t('Penanya','Learner')
  return ['['+who+' | curious] '+q+'?', '['+t('Pemandu','Guide')+' | gentle] '+a,
    '['+who+' | happy] '+t('Sekarang aku mengerti. Terima kasih!','Now I understand. Thank you!')].join('\n\n')
}
