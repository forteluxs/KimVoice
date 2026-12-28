import {useEffect,useState} from 'react'
import {api,media,root} from '../api'
import type {Job,Translate} from '../model'
import type {Asset,Score,Settings,Vocal} from './model'

type Take=Asset & {score:Score,vocal:Vocal}
type Match={asset:string,expected?:string,wer:number,heard:string,alignment:{expected:string,heard:string,start:number|null,end:number|null}[]}
export type Controls={assets:Asset[],jobs:Job[],run:(action:()=>Promise<void>)=>Promise<void>}
type Props=Controls & {score:Score,index:number,t:Translate,busy:boolean,invalid:boolean,update:(s:Score)=>void}
const defaults:Settings={expression:'clear',cleanup:true,harmony:0,correction:100,source:null}

async function download(score:Score){
  const response=await fetch(root+'post/vocals/midi',{method:'POST',headers:{'X-Studio':'1','Content-Type':'application/json'},body:JSON.stringify(score)})
  if(!response.ok)throw Error('Periksa nada / Check score')
  const a=document.createElement('a')
  a.href=URL.createObjectURL(await response.blob())
  a.download='kimvoice.mid'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),10000)
}

function Player({take,t}:{take:Take,t:Translate}){
  const {vocal:v}=take
  return <section className="vtPlayer">
    <strong>{take.name} · {take.id.slice(0,6)}</strong>
    <audio controls preload="none" src={media(take.id)}/>
    <span>{t('Galat nada','Pitch error')} · {v.mae??'—'} ct · {v.detected}/{v.rows.filter(r=>r.source_ms).length} {t('terdeteksi','detected')}</span>
    {v.rows.some(r=>r.source_ms&&(r.voiced??0)<40)&&<p>{t('Ada nada lemah. Dengarkan dan ulangi jika perlu.','Weak pitch detected. Listen and redo if needed.')}</p>}
    <div className="vtMetrics">{v.rows.map((r,i)=><div key={i}>
      <b>{take.score.notes[i].lyric}</b> · {take.score.notes[i].midi}
      <small>{(r.start/v.rate).toFixed(2)}–{(r.end/v.rate).toFixed(2)} s</small>
      {r.source_ms&&<><small>{t('Asal','Input')} {r.source_ms.join('–')} ms</small>
        <meter aria-label={t('Bersuara','Voiced')} max={100} value={r.voiced}/>
        <small>{r.cents??'—'} ct · {r.voiced}%</small></>}
    </div>)}</div>
    {v.backing&&<div className="row">Harmony <audio controls preload="none" src={media(v.backing)}/></div>}
  </section>
}

export function Vocals({assets,jobs,run,score,index,t,busy,invalid,update}:Props){
  const [settings,set]=useState(defaults),[id,select]=useState(''),[other,compare]=useState('')
  const [review,show]=useState<Match>()
  const [lyrics,write]=useState('')
  const [error,warn]=useState('')
  const takes=assets.filter((a):a is Take=>!!a.vocal&&!!a.score)
  const a=takes.find(x=>x.id===id)??takes[0],b=takes.find(x=>x.id===other)
  useEffect(()=>write(''),[a?.id])
  const patch=(p:Partial<Settings>)=>set({...settings,...p})
  const last=jobs.find(j=>j.kind==='vocal_review'&&j.parent===a?.id&&j.state==='done')?.id
  useEffect(()=>{
    if(!last)return
    let current=true
    api<{result:Match}>('jobs/'+last).then(j=>{if(current){show(j.result);warn('')}})
      .catch(e=>{if(current)warn(e.message)})
    return ()=>{current=false}
  },[last])
  function render(partial=false,fresh=false){
    return run(async()=>{
      await api('post/vocals/render',{score:settings.source?{...score,voice:null}:score,settings,fresh,
        ...(partial?{parent:a.id,index}:{})})
      select('')
    })
  }
  return <>
    <div className="row">
      <label>{t('Impor MIDI','Import MIDI')}<input type="file" accept=".mid,.midi" disabled={busy} onChange={e=>{
        const f=e.target.files?.[0];e.target.value=''
        if(f)void run(async()=>{
          const form=new FormData();form.set('file',f)
          const {notes,bpm}=await api<Score>('post/vocals/import',form)
          update({...score,notes,bpm})
        })
      }}/></label>
      <button disabled={busy||invalid} onClick={()=>run(()=>download(score))}>{t('Ekspor MIDI','Export MIDI')}</button>
      <label className="grow">{t('Sumber vokal WORLD','WORLD vocal source')}
        <select value={settings.source||''} onChange={e=>patch({source:e.target.value||null})}>
          <option value="">{t('Profil suara di atas','Voice profile above')}</option>
          {assets.filter(x=>x.duration<=60000).map(x=><option key={x.id} value={x.id}>{x.name} · {x.id.slice(0,6)}</option>)}
        </select></label>
    </div>
    {settings.source&&<p>{t('Gunakan vokal tunggal dengan suku kata yang sama. Profil dan pelafalan diabaikan.','Use solo vocals with matching syllables. Voice profile and readings are ignored.')}</p>}
    <div className="row">
      <label>{t('Ekspresi','Expression')}<select value={settings.expression} onChange={e=>patch({expression:e.target.value})}>
        <option value="clear">{t('Jernih','Clear')}</option><option value="soft">{t('Lembut','Soft')}</option><option value="bold">{t('Tegas','Bold')}</option></select></label>
      <label>{t('Harmoni','Harmony')}<select value={settings.harmony} onChange={e=>patch({harmony:+e.target.value})}>
        <option value={0}>—</option><option value={7}>+7 st</option><option value={-12}>−12 st</option></select></label>
      <label>{t('Koreksi','Correction')} · {settings.correction}%<input type="range" value={settings.correction} onChange={e=>patch({correction:+e.target.value})}/></label>
      <label><input type="checkbox" checked={settings.cleanup} onChange={e=>patch({cleanup:e.target.checked})}/> Denoise + de-ess</label>
      <button className="primary" disabled={busy||invalid} onClick={()=>render()}>{t('Buat vokal','Generate vocal')} · WORLD</button>
      {!settings.source&&<button disabled={busy||invalid} onClick={()=>render(false,true)}>{t('Take baru','Fresh take')}</button>}
    </div>
    {a&&<>
      <div className="row">
        <label className="grow">A<select value={a.id} onChange={e=>select(e.target.value)}>
          {takes.map(x=><option key={x.id} value={x.id}>{x.name} · {x.id.slice(0,6)}</option>)}</select></label>
        <button onClick={()=>{update(a.score);set(a.vocal.settings)}}>{t('Muat A','Load A')}</button>
        <label className="grow">B<select value={other} onChange={e=>compare(e.target.value)}>
          <option value="">{t('Bandingkan','Compare')}</option>
          {takes.filter(x=>x.id!==a.id).map(x=><option key={x.id} value={x.id}>{x.name} · {x.id.slice(0,6)}</option>)}</select></label>
      </div>
      <p>{t('Muat A lalu ubah satu nada tanpa mengubah ketuk. Meter menunjukkan persentase suara bernada.','Load A and edit one note without changing its length. Meters show the voiced percentage.')}</p>
      <div className="vtPair"><Player take={a} t={t}/>{b&&a.id!==b.id&&<Player take={b} t={t}/>}</div>
      <div className="row">
        <button disabled={busy||invalid||score.notes[index].lyric==='-'} onClick={()=>render(true,!settings.source)}>{t('Ulang nada','Redo note')} {index+1} · A</button>
        <label className="grow">{t('Lirik utuh A (opsional)','Full lyrics A (optional)')}<input maxLength={2000} placeholder={a.name} value={lyrics} onChange={e=>write(e.target.value)}/></label>
        <button disabled={busy} onClick={()=>run(async()=>{await api('post/vocals/review/'+a.id,{text:lyrics.trim()||null})})}>{t('Cek lirik A','Check lyrics A')} · Whisper</button>
      </div>
      {error&&<p role="alert">{error}</p>}
      {review?.asset===a.id&&<details open><summary>WER {review.wer}% · {t('ASR bisa keliru saat bernyanyi','ASR can mishear singing')}</summary>
        <p>{review.expected} → {review.heard||'—'}</p>
        {review.alignment.map((r,i)=><div key={i}>{r.expected||'—'} → {r.heard||'—'} · {r.start??'—'}–{r.end??'—'} ms</div>)}</details>}
    </>}
  </>
}
