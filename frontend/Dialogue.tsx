import {useState} from 'react'
import type {Project,Scene,Translate,Voice} from './model'
import {assignCast,dialogueDraft,matchVoice,parseDialogue,toneLabel,type Turn} from './dialogue'
import tones from './tones.json'

type Props={p:Project,voices:Voice[],t:Translate,patch:(v:Partial<Project>)=>void,select:(i:number)=>void}
export function Dialogue({p,voices,t,patch,select}:Props){
  const [script,write]=useState('')
  const [question,ask]=useState('')
  const [answer,reply]=useState('')
  const [choices,choose]=useState(new Map<string,string>())
  const [notice,report]=useState('')
  const active=voices.filter(v=>!v.archived)
  const live=new Set(active.map(v=>v.id))
  const draft=dialogueDraft(question,answer,t)
  const sample=t('[Narator | tenang] Suatu sore, Bimo menghampiri kakeknya.\n\n[Bimo | penasaran] Kakek, mengapa kita harus bersabar?\n\n[Wirya | lembut] Karena hal baik membutuhkan waktu.\n\n[Bimo | gembira] Wah, sekarang aku mengerti!',
    '[Narrator | calm] One afternoon, Bimo walked over to his grandfather.\n\n[Bimo | curious] Grandpa, why should we be patient?\n\n[Wirya | gentle] Good things take time.\n\n[Bimo | happy] Now I understand!')
  const current=new Map<string,Set<string>>()
  for(const s of p.scenes)if(s.speaker){
    if(!current.has(s.speaker))current.set(s.speaker,new Set())
    current.get(s.speaker)!.add(s.voice??'')
  }
  let turns:Turn[]=[],error=''
  if(script.trim())try{turns=parseDialogue(script,t)}catch(e){error=(e as Error).message}
  const cast=new Map<string,string>()
  for(const {speaker} of turns)if(!cast.has(speaker)){
    const ids=current.get(speaker)
    const id=choices.get(speaker)??(ids?(ids.size===1?[...ids][0]:''):matchVoice(speaker,active))
    cast.set(speaker,live.has(id)?id:'')
  }
  const empty=p.scenes.length===1&&!p.scenes[0].text.trim()&&!p.scenes[0].speaker
  const existing=empty?[]:p.scenes
  const full=turns.length+existing.length>2000
  const options=<><option value="">{t('Pilih profil','Select profile')}</option>
    {active.map(v=><option key={v.id} value={v.id}>{v.name} · {v.category||v.id.slice(0,6)}</option>)}</>
  function append(text:string){
    write(old=>[old.trimEnd(),text].filter(Boolean).join('\n\n'));report('')
  }
  function apply(){
    const rows=assignCast(turns,cast).map(s=>({...s,chapter:existing.at(-1)?.chapter??s.chapter}))
    patch({scenes:existing.concat(rows)})
    select(existing.length);report(t('Segmen ditambahkan','Segments added')+' · '+rows.length)
    write('');choose(new Map())
  }
  function recast(speaker:string,voice:string){
    if(!live.has(voice))return
    patch({scenes:p.scenes.map((s):Scene=>s.speaker===speaker&&s.voice!==voice?{...s,voice,take:null}:s)})
    choose(old=>new Map(old).set(speaker,voice))
  }
  return <details className="dialogue">
    <summary>{t('Studio dialog','Dialogue studio')} · {current.size} {t('peran','roles')}</summary>
    {current.size>0&&<fieldset><legend>{t('Ganti suara per peran','Recast a role')}</legend>
      <small>{t('Perubahan berlaku untuk semua baris peran ini dan melepas pilihan take yang berubah.','Changes apply to all lines for the role and clear affected takes.')}</small>
      {[...current].map(([name,ids])=><label key={name}>{name} {ids.size>1?t('· campuran','· mixed'):''}
        <select value={ids.size===1?[...ids][0]:''} onChange={e=>recast(name,e.target.value)}>{options}</select></label>)}
    </fieldset>}
    <p>{t('Tulis [Nama | ekspresi] sebelum tiap giliran. Pilih profil untuk tiap nama. Baris lama tetap ada.','Start each turn with [Name | expression]. Assign a profile to each name. Existing lines are kept.')}</p>
    <small>{Object.keys(tones).map(id=>toneLabel(id,t)).join(' · ')}</small>
    <div className="row"><button onClick={()=>append(sample)}>{t('Tambah contoh','Add example')}</button></div>
    <details><summary>{t('Buat dialog tanya jawab','Generate Q&A')}</summary>
      <label>{t('Pertanyaan','Question')}<input value={question} onChange={e=>ask(e.target.value)} maxLength={1999}/></label>
      <label>{t('Jawaban','Answer')}<textarea rows={2} value={answer} onChange={e=>reply(e.target.value)} maxLength={2000}/></label>
      <button disabled={!draft} onClick={()=>append(draft)}>{t('Susun tiga giliran','Draft three turns')}</button>
    </details>
    <textarea aria-label={t('Naskah dialog','Dialogue script')} value={script} rows={7} placeholder={sample}
      onChange={e=>{write(e.target.value);report('')}}/>
    {script.trim()&&<small>{t('Tambahkan ke naskah sebelum menyimpan atau meninggalkan editor.','Append to the script before saving or leaving the editor.')}</small>}
    {error&&<p role="alert">{error}</p>}
    {full&&<p role="alert">{t('Proyek melebihi 2000 segmen','Project exceeds 2000 segments')}</p>}
    {[...cast].map(([name,id])=><label key={name}>{t('Suara untuk ','Voice for ')}{name}
      <select value={id} onChange={e=>choose(new Map(choices).set(name,e.target.value))}>{options}</select></label>)}
    <button className="primary" disabled={!turns.length||full||[...cast.values()].includes('')} onClick={apply}>
      {t('Tambahkan ke naskah','Append to script')} · {turns.length}</button>
    {notice&&<p role="status">{notice}</p>}
  </details>
}
