import {useState} from 'react'
import {api,media} from './api'
import type {Job,Reference,Translate} from './model'
import {SpeechLanguages} from './SpeechLanguages'
import './cloning.css'

type Props={t:Translate,submit:(task:Promise<string>)=>void}
type Scan={clips:Reference[],screened:number}
type Comparison={script:string,best:number,voice:string,rows:{file:string,reference:string,heard:string,wer:number|null,cer:number|null,mos:number|null,similarity:number}[]}
const styles={
  neutral:['Netral','Neutral'],question:['Pertanyaan','Question'],happy:['Ceria','Happy'],
  sad:['Sedih','Sad'],angry:['Marah','Angry'],serious:['Tegas','Serious'],
  gentle:['Lembut','Gentle'],moved:['Terharu','Moved']
} as const
export function styleName(value:string,t:Translate){
  const label=styles[value as keyof typeof styles]
  return label?t(label[0],label[1]):value
}

export function CloneImport({t,submit}:Props){
  const [uploading,setUploading]=useState(false)
  return <form onSubmit={e=>{
    e.preventDefault()
    if(uploading)return
    setUploading(true)
    submit(api<string>('cloning/scan',new FormData(e.currentTarget)).finally(()=>setUploading(false)))
  }}>
    <h3>{t('Kloning dari rekaman panjang','Clone from a long recording')}</h3>
    <p>{t('Saring hingga 48 potongan dan tinjau maksimal 12 referensi. Hasil tersimpan di Antrean & riwayat.','Screen up to 48 clips and review up to 12 references in Queue & history.')}</p>
    <label>{t('Audio atau video · maks. 1 GiB, 4 jam','Audio or video · max 1 GiB, 4 h')}
      <input required type="file" name="file" accept="audio/*,video/*,.aac,.m4a"/></label>
    <div className="pair">
      <label>{t('Bahasa sumber','Source language')}<select name="language" defaultValue="auto"><SpeechLanguages arabic t={t}/></select></label>
      <label>{t('Pembicara','Speakers')}<select name="speakers">
        <option value="0">Auto</option>{Array.from({length:12},(_,i)=><option key={i}>{i+1}</option>)}</select></label>
    </div>
    <label className="check"><input name="isolate" type="checkbox" value="true"/>{t('Pisahkan vokal dari musik · Demucs, lebih lambat','Isolate vocals from music · Demucs, slower')}</label>
    <small>{t('Gunakan rekaman berizin. Hindari suara yang tumpang tindih. File diproses dan disimpan lokal.','Use authorized recordings. Avoid overlapping speech. Files are processed and stored locally.')}</small>
    <button disabled={uploading} className="primary">{uploading?t('Menyiapkan audio…','Preparing audio…'):t('Analisis rekaman','Analyze recording')}</button>
  </form>
}

export function References({refs,t}:{refs:Reference[],t:Translate}){
  return <details><summary>{t('Referensi otomatis','Automatic references')} · {refs.length}</summary>
    {refs.map((r,i)=><div className="cloneRow" key={r.id}>
      <b>{i===0?'★ ':''}{styleName(r.style,t)} · {r.language.toUpperCase()} · {r.seconds} s</b>
      <audio controls preload="none" src={media(r.id)}/><span dir="auto">{r.transcript}</span>
    </div>)}
  </details>
}

function Selection({scan,data,t,submit}:{scan:string,data:Scan}&Props){
  const [rows,setRows]=useState(data.clips)
  const [speaker,choose]=useState(rows[0].speaker)
  const [excluded,exclude]=useState<string[]>([])
  const group=rows.filter(r=>r.speaker===speaker)
  const selected=group.filter(r=>!excluded.includes(r.id))
  const change=(id:string,values:Partial<Reference>)=>setRows(rows.map(r=>r.id===id?{...r,...values}:r))
  return <form className="cloneReview" onSubmit={e=>{
    e.preventDefault()
    const values=Object.fromEntries(new FormData(e.currentTarget))
    const choices=selected.map(({id,style,language,transcript})=>({id,style,language,transcript}))
    submit(api('cloning/build',{...values,scan,choices}))
  }}>
    <p>{data.screened} {t('potongan diperiksa. Dengarkan satu per satu dan keluarkan suara yang berbeda.','clips screened. Listen to each one and exclude other speakers.')}</p>
    <div className="row">
      {[...new Set(rows.map(r=>r.speaker))].sort((a,b)=>a-b).map(n=>
        <button key={n} type="button" aria-pressed={n===speaker} className={n===speaker?'active':''} onClick={()=>choose(n)}>
          {t('Pembicara','Speaker')} {n} · {rows.filter(r=>r.speaker===n).length}</button>)}
    </div>
    <div className="cloneGrid">
      {group.map(row=>{
        const checked=!excluded.includes(row.id)
        return <div className="cloneRow" key={row.id}>
          <label className="check"><input type="checkbox" checked={checked} onChange={()=>exclude(checked?[...excluded,row.id]:excluded.filter(x=>x!==row.id))}/>
            {row.start} s · {row.seconds} s · {t('Skor','Score')} {row.score}/100</label>
          <small>DNSMOS {row.mos??'—'} · {t('Konsistensi','Consistency')} {row.consistency??'—'}</small>
          <audio controls preload="none" src={media(row.id)}/>
          {checked&&<>
            <div className="pair">
              <label>{t('Bahasa','Language')}<select value={row.language} onChange={e=>change(row.id,{language:e.target.value})}><SpeechLanguages arabic t={t}/></select></label>
              <label>{t('Ekspresi','Expression')}<select value={row.style} onChange={e=>change(row.id,{style:e.target.value})}>
                {Object.keys(styles).map(k=><option value={k} key={k}>{styleName(k,t)}</option>)}</select></label>
            </div>
            <label>{t('Transkrip','Transcript')}<textarea dir="auto" required maxLength={2000} value={row.transcript} onChange={e=>change(row.id,{transcript:e.target.value})}/></label>
          </>}
        </div>
      })}
    </div>
    <div className="pair">
      <label>{t('Nama profil','Profile name')}<input name="name" maxLength={150} required pattern=".*\S.*"/></label>
      <label>{t('Bahasa uji','Test language')}<select name="language" defaultValue="id">
        <option value="id">Indonesia</option><option value="en">English</option><option value="ar">العربية</option></select></label>
    </div>
    <label>{t('Kalimat uji','Test sentence')}<input name="test" dir="auto" maxLength={180} placeholder={t('Kosongkan untuk contoh bawaan','Leave blank for a default example')}/></label>
    <small>{t('Maksimal tiga referensi terbaik diuji memakai kalimat yang sama. Semua pilihan disimpan untuk narasi dan LoRA.','Up to three top references are tested with the same sentence. All selections are saved for narration and LoRA.')}</small>
    <button className="primary" disabled={!selected.length||selected.some(r=>!r.transcript.trim())}>{t('Bandingkan dan buat profil','Compare and create profile')} · {selected.length}</button>
  </form>
}

export function CloneResult({job,t,submit}:{job:Job}&Props){
  const [data,setData]=useState<Scan|Comparison>()
  const [error,fail]=useState('')
  const [busy,setBusy]=useState(false)
  async function read(){
    setBusy(true);fail('')
    try{setData((await api<{result:Scan|Comparison}>('jobs/'+job.id)).result)}
    catch(e){fail(String(e))}finally{setBusy(false)}
  }
  return <details onToggle={e=>{if(e.currentTarget.open&&!data&&!busy)void read()}}>
    <summary>{job.kind==='clone_scan'?t('Tinjau dan pilih referensi','Review and select references'):t('Bandingkan hasil kloning','Compare clones')}</summary>
    {error&&<p role="alert">{error} <button onClick={read}>{t('Coba lagi','Retry')}</button></p>}
    {busy&&<small>{t('Memuat…','Loading…')}</small>}
    {data&&('clips' in data?<Selection scan={job.id} data={data} t={t} submit={submit}/>:<>
      <p dir="auto">{data.script}</p>
      <div className="cloneGrid">{data.rows.map((r,i)=><div key={r.file} className="cloneRow">
        <b>{i===data.best?'★ '+t('Pilihan otomatis','Automatic pick')+' · ':''}Take {i+1}</b>
        <small>{t('Referensi','Reference')}</small><audio controls preload="none" src={media(r.reference)}/>
        <small>{t('Hasil','Output')}</small><audio controls preload="none" src={media(r.file)}/>
        <span dir="auto">{r.heard}</span>
        <small>WER {r.wer}% · CER {r.cer}% · DNSMOS {r.mos??'—'} · {t('Kemiripan','Similarity')} {r.similarity}</small>
      </div>)}</div>
    </>)}
  </details>
}
