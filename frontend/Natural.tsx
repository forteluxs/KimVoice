import {useState} from 'react'
import type {Project,Scene,Translate} from './model'
import {api} from './api'

type Stats={duration:number,pitch:number|null,gaps:number[],wpm:number|null,pause:number|null}
export function Natural({p,patch,t}:{p:Project,patch:(v:Partial<Project>)=>void,t:Translate}){
  const [stats,setStats]=useState<Stats>()
  const [note,setNote]=useState('')
  const [working,setWorking]=useState(false)
  const [proposal,setProposal]=useState<{before:Scene[],after:Scene[],comma:number}>()
  const valid=proposal&&proposal.before===p.scenes&&proposal.comma===p.pauses.comma
  async function run(action:()=>Promise<void>){
    setNote('');setWorking(true)
    try{await action()}catch(e){setNote(String(e))}finally{setWorking(false)}
  }
  const breaks=stats?.gaps.filter(x=>x>=500)??[]
  return <div className="natural">
    <label className="check"><input type="checkbox" checked={!!p.natural} onChange={e=>patch({natural:e.target.checked})}/>{t('Narasi natural','Natural narration')}</label>
    <small>{t('Atur tempo, akhir pertanyaan dan pelafalan. Aktifkan juga redam derau untuk mengurangi bunyi klik.','Adjust pace, question endings and pronunciation. Enable denoising too to reduce clicks.')}</small>
    <details><summary>{t('Jeda napas & referensi','Breaths & reference')}</summary>
      <p>{t('Pisahkan klausa panjang. Segmen dengan take, trim atau ejaan manual tetap utuh.','Split long clauses. Segments with takes, trims or manual readings stay intact.')}</p>
      <button disabled={working} onClick={()=>run(async()=>{
        const after=await api<Scene[]>('breaths',p)
        setProposal({before:p.scenes,after,comma:p.pauses.comma})
      })}>{t('Cari jeda napas','Find breath pauses')}</button>
      {valid&&<p>{proposal.before.length} → {proposal.after.length} {t('segmen','segments')} <button disabled={proposal.after.length===p.scenes.length} onClick={()=>patch({scenes:proposal.after})}>{t('Terapkan','Apply')}</button></p>}
      <form onSubmit={e=>{
        e.preventDefault()
        const data=new FormData(e.currentTarget)
        setStats(undefined)
        void run(async()=>setStats(await api<Stats>('analyze',data)))
      }}>
        <label>{t('Referensi lokal · 1–120 detik','Local reference · 1–120 seconds')}<input name="file" required type="file" accept="audio/*" onChange={()=>setStats(undefined)}/></label>
        <textarea name="transcript" maxLength={5000} rows={2} onChange={()=>setStats(undefined)} placeholder={t('Transkrip untuk estimasi kata/menit','Transcript for words/min estimate')}/>
        <button disabled={working}>{t('Analisis referensi','Analyze reference')}</button>
      </form>
      {stats&&<>
        <p>{stats.duration/1000} s · {stats.pitch??'–'} Hz · {stats.wpm??'–'} {t('kata/menit','words/min')}</p>
        <small>{t('Jeda','Pauses')} · {stats.gaps.slice(0,20).join(', ')||'–'} ms</small>
        {!!breaks.length&&<button onClick={()=>patch({pauses:{...p.pauses,period:Math.min(15000,Math.round(breaks.reduce((a,b)=>a+b)/breaks.length))}})}>{t('Pakai rata-rata jeda panjang untuk titik','Use mean long pause for periods')}</button>}
      </>}
      {note&&<p role="alert">{note}</p>}
    </details>
    <label>{t('Kontrol kualitas','Quality control')}
      <select value={p.quality??'off'} onChange={e=>patch({quality:e.target.value as Project['quality']})}>
        <option value="off">{t('Nonaktif','Off')}</option><option value="audio">{t('Audio & konsistensi','Audio & consistency')}</option>
        <option value="asr">{t('Audio + Whisper lokal · lebih lambat','Audio + local Whisper · slower')}</option>
      </select>
    </label>
    {p.quality&&p.quality!=='off'&&p.provider!=='laras'&&<label className="check"><input type="checkbox" checked={!!p.repair} onChange={e=>patch({repair:e.target.checked})}/>{t('Perbaiki segmen bermasalah','Retry flagged clips')}</label>}
    {p.repair&&p.quality&&p.quality!=='off'&&p.provider!=='laras'&&<label>{t('Batas percobaan ulang per segmen','Retry limit per segment')}
      <select value={p.retry_limit??1} onChange={e=>patch({retry_limit:Number(e.target.value)})}>{[1,2,3].map(n=><option key={n}>{n}</option>)}</select>
      <small>{t('Take yang dipilih manual dipertahankan.','Manually selected takes are preserved.')}</small></label>}
  </div>
}
