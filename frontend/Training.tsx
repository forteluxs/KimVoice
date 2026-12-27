import {useState} from 'react'
import {api,media} from './api'
import type {Library,Translate,Voice} from './model'

type Submit=(request:Promise<string>)=>void
type Report={seconds:number,samples:{id:string,seconds:number,peak:number,db:number,warnings:string[]}[]}
type Pair={payload:{text:string,seed:number,steps:number},result:{
  base:{file:string,seconds:number},tuned:{file:string,seconds:number},identical:boolean
}}

export function Training({voices,t,name,submit}:{voices:Voice[],t:Translate,name:string,submit:Submit}){
  const [texts,setTexts]=useState<Record<string,string>>({})
  const [report,setReport]=useState<Report>()
  const [error,setError]=useState('')
  const [checking,setChecking]=useState(false)
  const [steps,setSteps]=useState(10)
  const samples=Object.keys(texts)
  const warnings:Record<string,string>={
    length:t('Di luar rentang 3–10 detik','Outside 3–10 s'),
    quiet:t('Suara pelan','Low level'),peak:t('Puncak mendekati batas','Peak near limit')
  }
  function edit(id:string,value?:string){
    const next={...texts}
    if(value===undefined)delete next[id]
    else next[id]=value
    setTexts(next);setReport(undefined);setError('')
  }
  async function check(){
    setChecking(true)
    try{setReport(await api<Report>('training/check',{samples,transcripts:texts}));setError('')}
    catch(e){setReport(undefined);setError((e as Error).message)}
    finally{setChecking(false)}
  }
  const available=voices.flatMap(v=>(v.references?.map((r,i)=>({
    id:r.id,name:v.name+' · '+(i+1)+' · '+r.language.toUpperCase(),transcript:r.transcript
  }))??[v]).filter(r=>!v.archived||r.id in texts))
  const valid=samples.length>0&&samples.length<=100&&samples.every(k=>texts[k].trim())
  return <form onSubmit={e=>{
    e.preventDefault()
    if(!report||!valid||checking)return
    const data=new FormData(e.currentTarget)
    submit(api('training',{name,samples,transcripts:texts,steps,language:data.get('language'),
      rank:Number(data.get('rank')),learning_rate:Number(data.get('lr')),seed:Number(data.get('seed'))}))
  }}>
    <p>{t('Pilih rekaman berizin dari satu pembicara. Koreksi transkrip hanya berlaku untuk adapter ini.','Choose authorized recordings of one speaker. Corrections apply only to this adapter.')}</p>
    {!available.length&&<p>{t('Tambahkan rekaman lewat Kloning dahulu.','Add a recording under Clone first.')}</p>}
    <fieldset disabled={checking} className="dataset">
      {available.map(v=>{
        const selected=v.id in texts
        const stats=report?.samples.find(s=>s.id===v.id)
        return <div key={v.id}>
          <label className="check"><input type="checkbox" checked={selected} onChange={e=>edit(v.id,e.target.checked?v.transcript:undefined)}/>{v.name}</label>
          {selected&&<>
            <audio controls preload="none" src={media(v.id)}/>
            <label>{t('Transkrip','Transcript')} · {v.name}<textarea required maxLength={2000} rows={3} value={texts[v.id]} onChange={e=>edit(v.id,e.target.value)}/></label>
            {stats&&<small>{stats.seconds} s · {stats.db} dBFS · Peak {stats.peak}
              {stats.warnings.map(w=><span className="caution" key={w}> · {warnings[w]}</span>)}</small>}
          </>}
        </div>
      })}
    </fieldset>
    <div className="row spread">
      <small>{samples.length} {t('sampel','samples')}{report&&' · '+report.seconds+' s'}</small>
      <button type="button" disabled={!valid||checking} onClick={check}>{checking?'…':t('Periksa audio','Check audio')}</button>
    </div>
    {error&&<p role="alert">{error}</p>}
    {report&&<p>{t('Pemeriksaan teknis selesai. Pastikan pembicara dan transkrip sesuai lewat uji dengar.','Technical checks complete. Listen to verify the speaker and transcripts.')}</p>}
    <div className="pair">
      <label>{t('Langkah','Steps')}<input required type="number" min={Math.max(1,samples.length)} max="1000" value={steps} onChange={e=>setSteps(+e.target.value)}/></label>
      <label>{t('Bahasa','Language')}<select name="language"><option value="id">Indonesia</option><option value="en">English</option><option value="ar">العربية</option></select></label>
    </div>
    <details><summary>{t('Parameter LoRA','LoRA settings')}</summary>
      <label>Rank<select name="rank" defaultValue="4">{[2,4,8,16].map(n=><option key={n}>{n}</option>)}</select></label>
      <label>{t('Laju belajar','Learning rate')}<input required type="number" name="lr" min=".000001" max=".001" step="any" defaultValue=".0001"/></label>
      <label>Seed<input required type="number" name="seed" min="0" max="2147483647" defaultValue="42"/></label>
    </details>
    <p>{t('Setiap sampel perlu minimal satu langkah. Model dasar tetap utuh.','Allow at least one step per sample. Base weights are preserved.')}</p>
    <button className="primary" disabled={!report||checking||!valid||!name.trim()||steps<samples.length}>{t('Mulai training','Start training')}</button>
  </form>
}

export function AdapterCard({adapter:a,library,t,submit}:{adapter:Library['adapters'][number],library:Library,t:Translate,submit:Submit}){
  const refs=library.voices.filter(v=>!v.archived)
  const [selected,set]=useState('')
  const sources=a.samples.map(id=>refs.find(v=>v.references?.some(r=>r.id===id))?.id??id)
  const reference=[selected,...sources,refs[0]?.id].find(id=>refs.some(v=>v.id===id))
  const compatible=a.base===library.model
  return <article className="adapter">
    <h3>LoRA · {a.name}</h3>
    <small>{a.steps} {t('langkah','steps')} · Rank {a.rank??4} · LR {a.learning_rate??.0001} · {a.samples.length} {t('sampel','samples')} {a.seconds?'· '+a.seconds+' s':''} · Loss {a.loss.toFixed(4)}</small>
    {!compatible?<p role="alert">{t('Versi model dasar berbeda.','Base model mismatch.')}</p>:!reference?
      <p>{t('Tambahkan atau pulihkan rekaman referensi.','Add or restore a reference recording.')}</p>:
      <form onSubmit={e=>{
        e.preventDefault()
        const data=new FormData(e.currentTarget)
        submit(api('training/compare',{adapter:a.id,reference,text:data.get('text'),seed:Number(data.get('seed')),language:a.language}))
      }}>
        <label>{t('Acuan suara','Voice reference')}<select value={reference} onChange={e=>set(e.target.value)}>
          {refs.map(v=><option key={v.id} value={v.id}>{v.name}</option>)}</select></label>
        <label>{t('Naskah uji A/B','A/B test script')}<textarea required name="text" maxLength={300} rows={2}
          defaultValue={a.language==='ar'?'كيف حالك؟':a.language==='en'?'Why is that?':'Mengapa demikian?'}/></label>
        <label>Seed<input type="number" required min="0" max="2147483647" name="seed" defaultValue={a.seed??42}/></label>
        <div className="row"><button className="primary">{t('Bandingkan A/B','Compare A/B')}</button>
          <button type="button" onClick={()=>submit(api('design',{adapter:a.id,name:a.name,reference}))}>{t('Buat profil dari adapter','Create profile from adapter')}</button></div>
        <small>{t('Profil memakai rekaman acuan. Efek LoRA terdengar saat sintesis.','Profiles retain the reference clip. LoRA applies during synthesis.')}</small>
      </form>}
  </article>
}

export function Comparison({id,t}:{id:string,t:Translate}){
  const [pair,show]=useState<Pair>()
  if(!pair)return <button onClick={async()=>show(await api<Pair>('jobs/'+id))}>{t('Dengar A/B','Listen to A/B')}</button>
  return <div className="ab">
    <p>{pair.payload.text} · Seed {pair.payload.seed} · {pair.payload.steps} {t('langkah','steps')}</p>
    {pair.result.identical&&<p className="caution">{t('Kedua audio identik. Coba kalimat uji lain.','Identical audio. Try another sentence.')}</p>}
    <div className="pair">{(['base','tuned'] as const).map(key=><label key={key}>
      {key==='base'?t('A · Model dasar','A · Base model'):'B · LoRA'} · {pair.result[key].seconds} s
      <audio controls preload="none" src={media(pair.result[key].file)}/></label>)}</div>
  </div>
}
