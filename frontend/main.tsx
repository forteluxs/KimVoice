import {useEffect,useRef,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {MotionConfig} from 'motion/react'
import {api,root,health} from './api'
import {blank,type Project,type Library,type Draft,type Job,type Render,type Stamp} from './model'
import {Editor} from './Editor'
import {Voices} from './Library'
import {Comparison} from './Training'
import {Player} from './Player'
import {AudioTools} from './AudioTools'
import {Developer} from './Developer'
import {Dashboard} from './Dashboard'
import {Projects} from './Projects'
import './style.css'

const storageKey='kimvoice.draft.v1'
function initial():Draft{
  try{const value=localStorage.getItem(storageKey);if(value)return JSON.parse(value)}
  catch{ /* Fall back to the database project list. */ }
  return {project:blank()}
}

function App(){
  const [english,language]=useState(localStorage.lang==='en')
  const t=(id:string,en:string)=>english?en:id
  const [light,theme]=useState(localStorage.theme==='light')
  const [page,go]=useState('home')
  const [toolJob,setToolJob]=useState('')
  const [draft,setDraft]=useState(initial)
  const [editorVersion,resetEditor]=useState(0)
  const {project:p,stamp}=draft
  const [lib,library]=useState<Library>({voices:[],projects:[],adapters:[],loaded:false,rate:24000,model:''})
  const [video,setVideo]=useState<string|null>(null)
  const [jobs,setJobs]=useState<Job[]>([])
  const [player,play]=useState<Render>()
  const [message,notify]=useState('')
  const [busy,setBusy]=useState(false)
  const [online,setOnline]=useState(false)
  const pending=useRef('')
  const [focus,setFocus]=useState('')
  const active=jobs.filter(j=>['running','queued','stopping'].includes(j.state))
  const current=jobs.find(j=>j.id===focus)??active[0]
  const tabs=[
    ['home','M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',t('Beranda','Home')],
    ['edit','M4 6h16M4 12h11M4 18h8',t('Editor suara','Voice editor')],
    ['voices','M4 10v4M8 6v12M12 3v18M16 7v10M20 9v6',t('Pustaka suara','Voice library')],
    ['projects','M3 6h7l2 3h9v11H3Z',t('Proyek','Projects')],
    ['jobs','M3 12a9 9 0 1 0 3-7L3 8m0-5v5h5m4 0v5l3 2',t('Antrean & riwayat','Queue & history')],
    ['tools','M3 9v6m4-10v14M12 2v20M17 6v12m4-9v6',t('Studio audio','Audio studio')],
    ['developer','M8 6l-6 6 6 6M16 6l6 6-6 6M14 3l-4 18','Developer'],
    ['settings','M4 6h16M4 18h16M9 3v6m6 6v6',t('Pengaturan','Settings')]
  ]
  const kindNames:Record<string,string>={
    tool:t('Alat audio','Audio tool'),comparison:t('Perbandingan A/B','A/B comparison'),takes:t('Variasi','Takes'),voice:t('Profil suara','Voice profile'),training:t('Pelatihan','Training'),
    render:t('Sintesis','Synthesis'),load:t('Muat model','Load model'),release:t('Lepas model','Unload model')
  }
  const states:Record<string,string>={running:t('Diproses','Running'),queued:t('Menunggu','Queued'),stopping:t('Menghentikan','Stopping'),done:t('Selesai','Done'),failed:t('Gagal','Failed'),cancelled:t('Dibatalkan','Cancelled')}
  const refresh=async()=>library(await api<Library>('library'))
  useEffect(()=>{
    const handle=(e:PromiseRejectionEvent)=>{notify(e.reason?.message||String(e.reason));e.preventDefault()}
    window.addEventListener('unhandledrejection',handle)
    const stream=new EventSource(root+'events')
    stream.onopen=()=>setOnline(true)
    stream.onerror=()=>setOnline(false)
    stream.onmessage=async e=>{
      const rows:Job[]=JSON.parse(e.data)
      setJobs(rows)
      const job=rows.find(j=>j.id===pending.current)
      if(job&&['done','failed','cancelled'].includes(job.state)){
        pending.current=''
        if(job.state==='done'&&job.kind==='render')await listen(job.id)
        if(job.error)notify(job.error)
      }
      await refresh()
    }
    void refresh()
    return ()=>{stream.close();window.removeEventListener('unhandledrejection',handle)}
  },[])
  useEffect(()=>{
    localStorage.theme=light?'light':'dark'
    document.documentElement.dataset.theme=localStorage.theme
    document.documentElement.lang=localStorage.lang=english?'en':'id'
  },[light,english])
  useEffect(()=>{try{localStorage.setItem(storageKey,JSON.stringify(draft))}catch{notify(t('Penyimpanan browser penuh','Browser storage full'))}},[draft])
  useEffect(()=>{void health().then(info=>setVideo(info.video))},[])
  function patch(change:Partial<Project>){setDraft(d=>({...d,project:{...d.project,...change}}))}
  function open(project:Project,stamp?:Stamp){
    if(p.scenes.some(s=>s.text)&&!window.confirm(t('Ganti draf aktif? Simpan dulu jika perlu.','Replace current draft? Save first if needed.')))return
    resetEditor(v=>v+1)
    pending.current='';setFocus('');setDraft({project,stamp});go('edit');play(undefined);notify('')
  }
  async function load(item:Stamp){
    const {id,revision,...project}=await api<Project&Stamp>('projects/'+item.id)
    open(project,{id,revision})
  }
  async function listen(key:string){
    play(await api<Render>('jobs/'+key))
  }
  async function save(){
    const next=await api<Stamp>(stamp?'projects/'+stamp.id+'?revision='+stamp.revision:'projects',p,stamp?'PUT':'POST')
    setDraft(d=>d.stamp===stamp?{...d,stamp:next}:d)
    notify(t('Tersimpan · revisi ','Saved · revision ')+next.revision)
    await refresh()
  }
  async function submit(request:Promise<string>){
    setBusy(true);notify('')
    try{
      const key=await request
      pending.current=key;setFocus(key)
      const job=await api<Job>('jobs/'+key)
      if(job.kind==='takes')return
      if(job.kind!=='render')go('jobs')
      else if(job.state==='done'){pending.current='';play(await api<Render>('jobs/'+key))}
    }finally{setBusy(false)}
  }
  function generate(project:Project,only?:number){
    if(project.scenes.some(x=>!x.text.trim()||x.text.length>2000)){
      notify(t('Isi tiap segmen dengan 1–2000 karakter.','Each segment needs 1–2000 characters.'));return
    }
    void submit(api('render',{project,only}))
  }
  return <div className="shell">
    <nav>
      <div className="brand"><svg width="34" height="34" viewBox="0 0 36 36" fill="none" stroke="currentColor" strokeWidth="4" strokeLinecap="round"><path d="M4 16v5m7-12v18m7-23v28m7-21v14m7-11v7"/></svg>KimVoice</div>
      <small>{t('Ruang kerja','Workspace')}</small>
      {tabs.map(([id,path,name])=><button key={id} aria-current={id===page?'page':undefined} className={id===page?'active':''} onClick={()=>{if(id==="tools")setToolJob("");go(id)}}>
        <svg width="19" height="19" viewBox="0 0 24 24" stroke="currentColor" fill="none" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={path}/></svg>{name}
        {id==='jobs'&&active.length>0&&<b>{active.length}</b>}</button>)}
      {video&&<a href={video} target="_blank" rel="noreferrer">KimvidGen ↗</a>}
      <div className="grow"/>
      <div className="row"><i className={online?'live':''}/> {online?'OmniVoice · CPU':t('Menghubungkan…','Connecting…')}</div>
    </nav>
    <main className={player?'playing':''}>
      <div className="row top"><span className="grow">Studio &nbsp; / &nbsp; {tabs.find(tab=>tab[0]===page)?.[2]}</span>
        <button onClick={()=>language(!english)}>{english?'ID':'EN'}</button>
        <button aria-label={t('Tema','Theme')} onClick={()=>theme(!light)}>{light?'☾':'☀'}</button>
        <button onClick={()=>open(blank())}>＋ {t('Proyek baru','New project')}</button></div>
      {message&&<div role="alert" className="row notice"><span className="grow">{message}</span><button onClick={()=>notify('')}>×</button></div>}
      {current&&page!=='jobs'&&<button className="status" onClick={()=>go('jobs')}>{current.title} · {states[current.state]} · {current.progress}/{current.total}</button>}
      {page==='home'&&<Dashboard lib={lib} jobs={jobs} t={t} go={go} load={load} listen={listen} resume={p.scenes.some(s=>!!s.text)}/>}
      {page==='edit'&&<Editor hasLaras={!!lib.providers?.includes('laras')} submit={submit} refreshKey={jobs.filter(j=>j.kind==='takes'||j.kind==='render').reduce((n,j)=>n+j.progress+(j.state==='done'?1:0),0).toString()} key={editorVersion} p={p} patch={patch} voices={lib.voices} t={t} generate={generate} save={save} busy={busy||!online}/>}
      {page==='voices'&&<Voices refresh={refresh} library={lib} t={t} submit={submit} useVoice={voice=>{patch({provider:"omnivoice",scenes:p.scenes.map(x=>({...x,voice}))});go('edit')}}/>}
      {page==='projects'&&<Projects items={lib.projects} video={video} t={t} open={open} load={load}/>}
      {page==='jobs'&&<section><h2>{t('Antrean & riwayat','Queue & history')}</h2>
        {!jobs.length&&<p>{t('Belum ada proses.','No jobs yet.')}</p>}
        {jobs.map(j=><article key={j.id}>
          <div className="row"><strong className="grow">{j.title}</strong><small>{states[j.state]} · {j.progress}/{j.total}</small>
          {active.includes(j)&&<button onClick={()=>api('cancel/'+j.id,{})}>{t('Batalkan','Cancel')}</button>}
          {['failed','cancelled'].includes(j.state)&&<button onClick={()=>submit(api('retry/'+j.id,{}))}>{t('Ulangi','Retry')}</button>}
          {j.state==='done'&&['render','takes'].includes(j.kind)&&<>
            <button onClick={async()=>open((await api<Render>('jobs/'+j.id)).payload.project)}>{t('Salin naskah','Copy script')}</button>
            {j.kind==='render'&&<button className="primary" onClick={()=>listen(j.id)}>▶ {t('Buka hasil','Open result')}</button>}</>}
          {j.state==='done'&&j.kind==='tool'&&<button onClick={()=>{setToolJob(j.id);go('tools')}}>{t('Buka di Studio audio','Open in Audio studio')}</button>}
          {j.state==='done'&&j.kind==='render'&&<button onClick={async()=>{
            await api('assets/render/'+j.id,{});setToolJob('');go('tools')
          }}>{t('Salin ke pustaka aset','Copy to asset library')}</button>}
          {j.state==='done'&&['voice','training'].includes(j.kind)&&<button onClick={()=>go('voices')}>{t('Lihat profil','Library')}</button>}
          </div>
          {j.kind==='comparison'&&j.state==='done'&&<Comparison id={j.id} t={t}/>}
          <small>{kindNames[j.kind]??j.kind} · {new Date(j.created).toLocaleString()}</small>
          {active.includes(j)&&<progress max={j.total} value={j.progress}/>}
          {j.error&&<p role="alert">{j.error}</p>}
        </article>)}</section>}
      {page==='tools'&&<AudioTools t={t} jobs={jobs} voices={lib.voices} target={toolJob}/>}
      {page==='developer'&&<Developer lib={lib} t={t} listen={listen}/>}
      {page==='settings'&&<section><h2>OmniVoice · CPU</h2><p>{lib.model} · {lib.rate} Hz · {lib.loaded?t('Aktif','Loaded'):t('Siaga','Standby')}</p>
        <div className="row"><strong>{t('Statistik','Dashboard')}</strong>
        <span>{lib.projects.length} {t('proyek','projects')} · {lib.voices.length} {t('suara','voices')} · {active.length} {t('aktif','active')}</span></div>
        <button disabled={lib.loaded} onClick={()=>submit(api('load',{}))}>{t('Muat model','Load model')}</button>
        <button disabled={!lib.loaded} onClick={()=>submit(api('release',{}))}>{t('Lepas model dari RAM','Unload model')}</button>
        <hr/><p>{t('Profil dan hasil disimpan di perangkat ini.','Profiles and audio stay on this device.')}</p>
        <p>{t('Draf otomatis disimpan di browser. Gunakan Simpan untuk menyimpan proyek ke SQLite.','Drafts save in your browser. Use Save to store a project in SQLite.')}</p></section>}
      {player&&<Player submit={submit} busy={busy||!online||active.some(j=>j.id===pending.current)} video={!!video} key={player.id} record={player} t={t} notify={notify} close={()=>play(undefined)}/>}
    </main>
  </div>
}
createRoot(document.getElementById('root')!).render(<MotionConfig reducedMotion="user"><App/></MotionConfig>)
