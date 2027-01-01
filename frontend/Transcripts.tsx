import {useEffect,useState} from 'react'
import {api} from './api'
import type {Job,Translate} from './model'
import type {Cue} from './Captions'

import {Highlights,Reader} from './TranscriptReview'
type Capabilities={kajian:boolean,max_bytes:number,max_seconds:number,youtube:boolean}
export function ShortSummary({t,cues,seek}:{t:Translate,cues:Cue[],seek:(c:Cue)=>void}){
  const [items,set]=useState<Cue[]>([])
  const [error,fail]=useState('')
  useEffect(()=>{
    let live=true
    set([]);fail('')
    api<Cue[]>('transcripts/summary',{cues}).then(rows=>{if(live)set(rows)}).catch(e=>{if(live)fail(String(e))})
    return ()=>{live=false}
  },[cues])
  return error?<p role="alert">{error}</p>:items.length?<Highlights items={items} t={t} seek={seek}/>:null
}

export function Transcripts({t,jobs,target,states}:{t:Translate,jobs:Job[],target:string,states:Record<string,string>}){
  const [config,set]=useState<Capabilities>()
  const [file,pick]=useState<File>()
  const [url,link]=useState('')
  const [youtube,mode]=useState(false)
  const [engine,choose]=useState('whisper')
  const [language,lang]=useState('auto')
  const [busy,lock]=useState(false)
  const [error,fail]=useState('')
  const [id,select]=useState(target)
  const list=jobs.filter(j=>j.kind==='transcript')
  const current=id?list.find(j=>j.id===id):list[0]
  useEffect(()=>{api<Capabilities>('transcripts').then(set).catch(()=>fail(t('Mulai ulang server KimVoice dan muat ulang.','Restart the KimVoice server and reload.')))},[])
  async function submit(){
    if(!config)return
    const speech=engine==='whisper'?language:engine==='murottal'?'ar':engine==='tiny-id'?'id':'auto'
    fail('');lock(true)
    try{
      if(youtube)select(await api<string>('transcripts/youtube',{url,language:speech,mode:engine}))
      else if(file){
        if(file.size>config.max_bytes)throw Error(t('Berkas melebihi batas.','File exceeds the limit.'))
        const data=new FormData()
        data.set('file',file)
        select(await api<string>('transcripts/file?language='+speech+'&mode='+engine,data))
      }
    }catch(e){fail(String(e))}finally{lock(false)}
  }
  return <div className="lab">
    <header><div><small>Whisper · Kajian Studio · {t('Pemrosesan lokal','Local processing')}</small><h1>{t('Transkripsi','Transcription')}</h1></div></header>
    <div className="labgrid">
      <aside className="panel">
        <div className="row">{[false,true].map(isURL=><button key={String(isURL)} className={youtube===isURL?'active':''}
          aria-pressed={youtube===isURL} onClick={()=>{mode(isURL);fail('')}}>{isURL?'YouTube':t('Berkas','File')}</button>)}</div>
        <label style={youtube?{display:"none"}:undefined}>{t('Audio atau video','Audio or video')}
          <input type="file" accept="audio/*,video/*" onChange={e=>pick(e.target.files?.[0])}/></label>
        {youtube&&<>
          <label>URL YouTube<input type="url" value={url} onChange={e=>link(e.target.value)} placeholder="https://youtu.be/…"/></label>
          <small>{t('Gunakan video percakapan publik yang berizin. Audio diunduh dan disimpan lokal.','Use an authorized public speech video. Audio is downloaded and stored locally.')}</small>
          {config&&!config.youtube&&<p role="alert">{t('Pasang yt-dlp lalu mulai ulang server.','Install yt-dlp and restart the server.')}</p>}
        </>}
        {config&&<small>{config.max_bytes/1024**3} GiB · {config.max_seconds/3600} {t('jam','hours')}</small>}
        <label>{t('Mesin transkripsi','Transcription engine')}<select value={engine} onChange={e=>choose(e.target.value)}>
          <option value="whisper">Whisper</option>
          <option disabled={!config?.kajian} value="tiny-id">TinyASR · Indonesia</option>
          <option disabled={!config?.kajian} value="mixed">Kajian · ID / AR / EN</option>
          <option disabled={!config?.kajian} value="murottal">Murottal · العربية</option>
        </select></label>
        {config&&!config.kajian&&<small>{t('Aktifkan Kajian dengan','Enable Kajian with')} <code>.venv/bin/python setup-kajian.py</code></small>}
        {engine!=='whisper'&&<small>{t('TinyASR eksperimental · Periksa kata dan rujukan sebelum menerbitkan.','Experimental TinyASR · Verify words and references before publishing.')}</small>}
        {engine==='whisper'&&<label>{t('Bahasa ucapan','Speech language')}<select value={language} onChange={e=>lang(e.target.value)}>
          <option value="auto">Auto</option><option value="id">Indonesia</option><option value="en">English</option><option value="ar">العربية</option></select></label>}
        <button className="primary" disabled={busy||!config||(youtube?!url.trim()||!config.youtube:!file)} onClick={submit}>
          {busy?t('Menyiapkan…','Preparing…'):t('Transkripsikan','Transcribe')}</button>
        {error&&<p role="alert">{error}</p>}
        <h3>{t('Riwayat','History')}</h3>
        <div className="assetList">{list.map(j=><button className={current?.id===j.id?'active':''} key={j.id} onClick={()=>select(j.id)}>
          <span>{j.title}</span><small>{states[j.state]}</small></button>)}</div>
      </aside>
      <section className="panel transcriptResult">
        {current?<>
          <h2>{current.title}</h2>
          {current.state==='done'?<Reader jobs={jobs} states={states} key={current.id} id={current.id} t={t}/>:<>
            <span>{states[current.state]} · {current.progress}/{current.total}</span>
            {current.error&&<p role="alert">{current.error}</p>}
            {['failed','cancelled'].includes(current.state)?
              <button onClick={()=>api<string>('retry/'+current.id,{}).then(select)}>{t('Coba lagi','Retry')}</button>:
              <><progress value={current.progress} max={current.total||1}/>
                <button disabled={current.state==='stopping'} onClick={()=>api('cancel/'+current.id,{})}>{t('Batalkan','Cancel')}</button></>}
          </>}
        </>:<><h2>{t('Transkrip dan ringkasan','Transcript and summary')}</h2>
          <p>{t('Pilih berkas atau tautan YouTube. Setelah selesai, dengarkan per bagian dan unduh teks atau subtitle.','Choose a file or YouTube link. Then listen by timestamp and download text or subtitles.')}</p></>}
      </section>
    </div>
  </div>
}
