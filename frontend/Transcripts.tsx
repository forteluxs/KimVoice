import {useEffect,useRef,useState} from 'react'
import {api,root,media} from './api'
import type {Job,Translate} from './model'
import type {Cue} from './Captions'

type Detail={payload:{source:string},result:{summary:Cue[],cues:Cue[]}}
type Capabilities={max_bytes:number,max_seconds:number,youtube:boolean}
function time(ms:number){
  const seconds=Math.floor(ms/1000)
  return [Math.floor(seconds/3600),Math.floor(seconds%3600/60),seconds%60].map(v=>String(v).padStart(2,'0')).join(':')
}

export function Highlights({t,items,seek}:{t:Translate,items:Cue[],seek:(c:Cue)=>void}){
  return <div className="highlights">
    <h3>{t('Ringkasan otomatis','Automatic summary')}</h3>
    <small>{t('Kalimat pilihan dari transkrip. Klik waktu untuk mendengarkan.','Selected transcript passages. Click a time to listen.')}</small>
    {items.map((cue,i)=><div className="passage" key={i}>
      <button onClick={()=>seek(cue)}>{time(cue.start)}</button><span>{cue.text}</span>
    </div>)}
  </div>
}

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

function Reader({id,t}:{id:string,t:Translate}){
  const [detail,show]=useState<Detail>()
  const [error,fail]=useState('')
  const [query,search]=useState('')
  const [page,turn]=useState(0)
  const player=useRef<HTMLAudioElement>(null)
  useEffect(()=>{
    let live=true
    api<Detail>('jobs/'+id).then(x=>{if(live)show(x)}).catch(e=>{if(live)fail(String(e))})
    return ()=>{live=false}
  },[id])
  function seek(c:Cue){
    const audio=player.current
    if(!audio)return
    audio.currentTime=c.start/1000
    void audio.play().catch(()=>fail(t('Periksa audio sumber.','Check the source audio.')))
  }
  if(!detail)return <p>{error||'…'}</p>
  const {cues,summary}=detail.result
  const rows=query?cues.filter(c=>c.text.toLowerCase().includes(query.toLowerCase())):cues
  const size=60
  return <>
    <audio controls ref={player} src={media(detail.payload.source)} preload="metadata"/>
    {error&&<p role="alert">{error}</p>}
    <div className="row">{['txt','srt','vtt','summary'].map(fmt=><a key={fmt} download href={root+'transcripts/'+id+'/'+fmt}>
      ↓ {fmt==='summary'?t('Ringkasan TXT','Summary TXT'):fmt.toUpperCase()}</a>)}</div>
    <Highlights t={t} items={summary} seek={seek}/>
    <div className="row"><h3 className="grow">{t('Transkrip','Transcript')} · {rows.length}</h3>
      <input className="search" type="search" placeholder={t('Cari kata…','Find words…')} value={query} onChange={e=>{turn(0);search(e.target.value)}}/></div>
    <div className="scrollText" key={page+query}>
      {rows.slice(page*size,(page+1)*size).map((cue,i)=><div key={i} className="passage"><button onClick={()=>seek(cue)}>{time(cue.start)}</button><span>{cue.text}</span></div>)}
    </div>
    {rows.length>size&&<div className="row">
      <button disabled={!page} onClick={()=>turn(page-1)}>← {t('Sebelumnya','Previous')}</button>
      {page+1} / {Math.ceil(rows.length/size)}
      <button disabled={(page+1)*size>=rows.length} onClick={()=>turn(page+1)}>{t('Berikutnya','Next')} →</button>
    </div>}
  </>
}

export function Transcripts({t,jobs,target,states}:{t:Translate,jobs:Job[],target:string,states:Record<string,string>}){
  const [config,set]=useState<Capabilities>()
  const [file,pick]=useState<File>()
  const [url,link]=useState('')
  const [youtube,mode]=useState(false)
  const [language,lang]=useState('auto')
  const [busy,lock]=useState(false)
  const [error,fail]=useState('')
  const [id,select]=useState(target)
  const list=jobs.filter(j=>j.kind==='transcript')
  const current=id?list.find(j=>j.id===id):list[0]
  useEffect(()=>{api<Capabilities>('transcripts').then(set).catch(()=>fail(t('Mulai ulang server KimVoice dan muat ulang.','Restart the KimVoice server and reload.')))},[])
  async function submit(){
    if(!config)return
    fail('');lock(true)
    try{
      if(youtube)select(await api<string>('transcripts/youtube',{url,language}))
      else if(file){
        if(file.size>config.max_bytes)throw Error(t('Berkas melebihi batas.','File exceeds the limit.'))
        const data=new FormData()
        data.set('file',file)
        select(await api<string>('transcripts/file?language='+language,data))
      }
    }catch(e){fail(String(e))}finally{lock(false)}
  }
  return <div className="lab">
    <header><div><small>Whisper · {t('Pemrosesan lokal','Local processing')}</small><h1>{t('Transkripsi','Transcription')}</h1></div></header>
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
        <label>{t('Bahasa ucapan','Speech language')}<select value={language} onChange={e=>lang(e.target.value)}>
          <option value="auto">Auto</option><option value="id">Indonesia</option><option value="en">English</option></select></label>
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
          {current.state==='done'?<Reader key={current.id} id={current.id} t={t}/>:<>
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
