import {useEffect,useState} from 'react'
import {api,media} from '../api'
import type {Job,Translate,Voice} from '../model'
import type {Asset} from './model'
import {defaults,musicHistory,request,type MusicMode,type Settings} from './music'

import {SongTools} from './SongTools'
import {renderSeconds,masterTake} from './song'
import {duration} from './progress'

type Capability={flash:boolean,swap:boolean,isolation:boolean}
type Result={best:string,reading?:string,takes?:{id:string,seed:number,cached:boolean,attempt?:number,steps?:number,previous_error?:string,
  quality:{score:number,rms:number,quiet:number,clipped:number}}[],metrics?:{pitch_error:number|null}}
type Props={master:(a:Asset)=>void,lufs:number,t:Translate,voices:Voice[],seconds:number,assets:Asset[],asset?:Asset,busy:boolean,jobs:Job[],
  submit:(route:string,body:unknown,auto:boolean)=>Promise<void>,pick:(id:string)=>void}
const key='kimvoice.music.v1'
function saved():Settings{
  try{return {...defaults,...JSON.parse(localStorage.getItem(key)||'{}')}}catch{return defaults}
}

export function Music({master,lufs,t,voices,seconds,assets,asset,busy,jobs,submit,pick}:Props){
  const [cap,setCap]=useState<Capability>()
  const [s,set]=useState(saved)
  const [error,warn]=useState('')
  const [swap,swapMode]=useState(false)
  const [voice,target]=useState(''),[isolate,separate]=useState(true),[background,bed]=useState(true)
  const [reading,show]=useState('')
  const [review,choose]=useState('')
  const [record,display]=useState<{id:string,result:Result}>()
  const songs=musicHistory(jobs,swap)
  const id=songs.find(j=>j.id===review)?.id??songs[0]?.id
  const result=record?.id===id?record?.result:undefined
  const vocal=s.mode!=='instrumental'
  const modes:[MusicMode,string][]=[['jingle',t('Jingle iklan','Ad jingle')],['song',t('Lirik ke lagu','Lyrics to song')],['instrumental','Instrumental']]
  const patch=(p:Partial<Settings>)=>{set({...s,...p});show('');warn('')}
  useEffect(()=>{api<Capability>('post/music').then(setCap).catch(()=>warn(t('Mulai ulang server KimVoice','Restart the KimVoice server')))},[])
  useEffect(()=>{
    try{localStorage.setItem(key,JSON.stringify(s))}catch{warn(t('Gagal menyimpan draf','Could not save draft'))}
  },[s])
  useEffect(()=>{
    if(!id)return
    let current=true
    api<{result:Result}>('jobs/'+id).then(j=>{if(current)display({id,result:j.result})}).catch(e=>warn(e.message))
    return ()=>{current=false}
  },[id])
  async function generate(preview=false,plan=false){
    warn('')
    try{
      const payload=request(s,seconds,preview)
      if(plan){
        const value=await api<{text:string,options:{lyrics:string}}>('post/music/plan',payload)
        show(value.text+'\n'+value.options.lyrics)
      }else{
        choose('')
        await submit('render',payload,!preview&&s.auto)
      }
    }catch(e){warn(String(e))}
  }
  const cost=renderSeconds(s,seconds),sample=renderSeconds(s,seconds,true)
  const tooLong=vocal&&!!s.direction?.trim()&&s.style.trim().length+s.direction.trim().length+2>600
  const missing=tooLong||s.mode==='jingle'&&!s.brand.trim()||s.mode==='song'&&!s.lyrics.trim()||!s.style.trim()
  return <div className="jpBox musicPane">
    <div className="row"><strong className="grow">{swap?'VoiceSwap':'ACE Music'} <small>{swap?'β':'Flash Q4'} · CPU</small></strong>
      {modes.map(([mode,label])=><button key={mode} aria-pressed={!swap&&s.mode===mode}
        onClick={()=>{swapMode(false);patch({mode})}}>{label}</button>)}
      <button aria-pressed={swap} onClick={()=>{swapMode(true);warn('')}}>Singing VoiceSwap β</button>
    </div>
    {!swap?<>{cap&&!cap.flash&&<p role="alert">{t('Instal Flash Q4 lalu mulai ulang','Install Flash Q4 and restart')} · docs/P16.md</p>}
      <p>{t('ACE Music membuat melodi dan aransemen dari deskripsi musik. Nada dan tempo bisa bervariasi.','ACE Music creates the melody and arrangement from your prompt. Notes and tempo may vary.')}</p>
      <SongTools {...{s,seconds,patch,t}}/>
      {tooLong&&<p role="alert">{t('Persingkat genre dan arahan vokal menjadi maksimal 600 karakter.','Shorten genre and vocal direction to 600 characters combined.')}</p>}
      <div className="musicGrid">
        <div>
          <div className="row">
            {s.mode==='jingle'&&<label className="grow">{t('Merek','Brand')}<input maxLength={80} value={s.brand} onChange={e=>patch({brand:e.target.value})}/></label>}
            <label className="grow">{t('Suasana','Mood')}<input maxLength={100} value={s.mood} onChange={e=>patch({mood:e.target.value})}/></label>
          </div>
          <label>{t('Genre, instrumen dan arahan','Genre, instruments and direction')}
            <textarea rows={3} maxLength={600} value={s.style} onChange={e=>patch({style:e.target.value})}/></label>
          <div className="row">
            <label>BPM · {s.bpm}<input type="range" min="50" max="200" value={s.bpm} onChange={e=>patch({bpm:+e.target.value})}/></label>
            <label>Seed<input type="number" min="0" max="4294967293" value={s.seed} onChange={e=>patch({seed:+e.target.value})}/></label>
            <button onClick={()=>patch({seed:Math.floor(Math.random()*4294967294)})}>{t('Acak','Shuffle')}</button>
          </div>
        </div>
        {vocal?<div>
          <div className="row">
            <label className="grow">{t('Bahasa','Language')}<select value={s.language} onChange={e=>patch({language:e.target.value as Settings['language']})}>
              <option value="id">Indonesia</option><option value="en">English</option></select></label>
            <label className="grow">{t('Vokal','Vocals')}<select value={s.vocal} onChange={e=>patch({vocal:e.target.value as Settings['vocal']})}>
              <option value="auto">Auto</option><option value="female">{t('Wanita','Female')}</option>
              <option value="male">{t('Pria','Male')}</option><option value="duet">Duet</option></select></label>
          </div>
          <label>{t('Lirik','Lyrics')}<textarea rows={3} maxLength={1500} value={s.lyrics} onChange={e=>patch({lyrics:e.target.value})}
            placeholder={s.mode==='jingle'?t('Kosongkan untuk memakai templat merek','Leave blank for a brand template'):t('Tulis lirik','Write lyrics')}/></label>
          <details><summary>{t('Pelafalan · satu pasangan per baris','Pronunciation · one pair per line')}</summary>
            <textarea aria-label={t('Pelafalan','Pronunciation')} rows={3} value={s.spelling} onChange={e=>patch({spelling:e.target.value})}/></details>
        </div>:<div><strong>{t('Musik latar tanpa lirik','Background music without lyrics')}</strong>
          <p>{t('Tulis genre dan instrumen. Sesuaikan durasi di timeline.','Describe the genre and instruments. Set duration in the timeline.')}</p></div>}
      </div>
      <div className="row">
        <label>CPU<select value={s.cores} onChange={e=>patch({cores:+e.target.value})}><option value={2}>2</option><option value={4}>4</option></select></label>
        <label>{t('Proses','Processing')}<select value={s.eco?'eco':'full'} onChange={e=>patch({eco:e.target.value==='eco'})}>
          <option value="eco">{t('Hemat · 8 langkah','Eco · 8 steps')}</option><option value="full">{t('Standar · 15 langkah','Standard · 15 steps')}</option></select></label>
        <label>Takes<select value={s.takes} onChange={e=>patch({takes:+e.target.value})}>{[1,2,3].map(x=><option key={x}>{x}</option>)}</select></label>
        <label className="musicCheck"><input type="checkbox" checked={s.auto} onChange={e=>patch({auto:e.target.checked})}/>{t('Isi trek musik kosong','Fill empty music track')}</label>
        <button disabled={missing} onClick={()=>generate(false,true)}>{t('Cek teks','Check text')}</button>
        <button disabled={!cap?.flash||busy||missing} onClick={()=>generate(true)}>{t('Coba 5 dtk','Try 5 sec')}</button>
        <button className="primary" disabled={!cap?.flash||busy||missing} onClick={()=>generate()}>{t('Buat musik','Generate music')} · {seconds}s × {s.takes}</button>
      </div>
      {cost&&sample&&<small>{t('Estimasi CPU tanpa cache','Uncached CPU estimate')} · {t('Pratinjau','Preview')} ≈ {duration(sample)} · {s.takes} take ≈ {duration(cost)}</small>}
      {reading&&<pre>{reading}</pre>}
    </>:<>
      <p>{t('Pilih audio berisi vokal 0,5–60 detik dan profil suara berizin. Nada tinggi dapat berubah.','Select a 0.5–60 second vocal recording and an authorized voice profile. High notes may drift.')}</p>
      <div className="row">
        <label className="grow">{t('Lagu sumber','Source song')}<select value={asset?.id||''} onChange={e=>pick(e.target.value)}>
          {assets.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
        <label className="grow">{t('Suara tujuan','Target voice')}<select value={voice} onChange={e=>target(e.target.value)}>
          <option value="">{t('Pilih profil','Choose profile')}</option>
          {voices.filter(v=>!v.archived).map(v=><option key={v.id} value={v.id}>{v.name}</option>)}</select></label>
        <label className="musicCheck"><input type="checkbox" checked={isolate} onChange={e=>separate(e.target.checked)}/>{t('Pisahkan vokal','Isolate vocals')}</label>
        {isolate&&<label className="musicCheck"><input type="checkbox" checked={background} onChange={e=>bed(e.target.checked)}/>{t('Pertahankan musik','Keep music')}</label>}
        <button className="primary" disabled={!asset||busy||!voice||!cap?.swap||isolate&&!cap?.isolation}
          onClick={()=>{choose('');void submit('swap',{asset:asset!.id,voice,isolate,keep_background:isolate&&background},false)}}>{t('Ganti vokal','Swap vocals')}</button>
      </div>
      {(!cap?.swap||isolate&&!cap?.isolation)&&<p>{t('Periksa instalasi VoiceSwap dan Demucs','Check VoiceSwap and Demucs setup')} · docs/P16.md</p>}
    </>}
    {error&&<p role="alert">{error}</p>}
    {result&&<div className="musicResults">
      <div className="row"><strong>{jobs.some(j=>j.kind===(swap?'music_swap':'music')&&['queued','running','stopping'].includes(j.state))?t('Hasil sebelumnya','Previous results'):t('Hasil','Results')}</strong><select aria-label={swap?t('Riwayat konversi','Swap history'):t('Riwayat musik','Music history')} value={id} onChange={e=>choose(e.target.value)}>
        {songs.map(j=><option key={j.id} value={j.id}>{j.title} · {j.id.slice(0,6)}</option>)}</select>
        {result.takes&&<small>{t('★ Skor teknis dari level, hening dan clipping. Cek lirik dengan mendengarkan.','★ Technical score from level, silence and clipping. Listen to check lyrics.')}</small>}</div>
      {(result.takes||[{id:result.best}]).map((row,i)=><div className="row" key={row.id}>
        <strong>{row.id===result.best?'★ ':''}Take {i+1}</strong>
        {'quality' in row&&<small>{row.quality.score}/100 · Seed {row.seed} {row.cached?' · Cache':''}</small>}
        {'quality' in row&&row.attempt===2&&<small>{t('Percobaan kedua','Second attempt')} · {row.steps} {t('langkah','steps')} · {row.previous_error}</small>}
        <audio controls preload="none" src={media(row.id)}/>
        <button onClick={()=>pick(row.id)}>{t('Pilih aset','Select asset')}</button>
        {!swap&&<a href="#motion" onClick={()=>sessionStorage.setItem('motion.take',JSON.stringify({job:id,take:row.id}))}>Motion Studio →</a>}
        {!swap&&<button disabled={busy||!assets.some(a=>a.id===row.id)} onClick={()=>{pick(row.id);swapMode(true);choose('')}}>Singing VoiceSwap →</button>}
        {assets.filter(a=>a.id===row.id&&masterTake(a,lufs)).map(a=><button disabled={busy} key={a.id}
          onClick={()=>master(a)}>{t('Master take ini','Master this take')} · {lufs} LUFS</button>)}
        <a download href={media(row.id)}>WAV ↓</a>
      </div>)}
      {result.metrics&&<small>{t('Deviasi nada median','Median pitch deviation')} · {result.metrics.pitch_error??'—'} st</small>}
    </div>}
  </div>
}
