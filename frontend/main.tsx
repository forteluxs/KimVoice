import {CloneResult} from './CloneStudio'
import {Evaluation} from './Evaluation'
import {lazy,Suspense,useEffect,useRef,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {MotionConfig} from 'motion/react'
import {api,root,health} from './api'
import {blank,type Project,type Library,type Draft,type Job,type Render,type Stamp} from './model'
import {Editor} from './Editor'
import {Voices} from './Library'
import {Comparison} from './Training'
import {Player} from './Player'
import {Transcripts} from './Transcripts'
import {AudioTools} from './AudioTools'
import {Developer} from './Developer'
import {JobProgress} from './post/JobProgress'
import {Dashboard} from './Dashboard'
import {Projects} from './Projects'
import '@fontsource-variable/dm-sans'
import '@fontsource-variable/newsreader'
import '@fontsource-variable/newsreader/wght-italic.css'
import './style.css'
import './studio.css'
import './home.css'
import './post/post.css'
import type {QuickDraft} from './QuickSpeech'

const PitchEditor=lazy(()=>import('./pitch/Editor'))
const MotionStudio=lazy(()=>import('./motion/Studio'))
const hashPages={post:'#jingle',motion:'#motion',pitch:'#pitch'}
function hashPage(){return Object.entries(hashPages).find(([,hash])=>hash===location.hash)?.[0]??'home'}
const Post=lazy(()=>import('./post/Post').then(m=>({default:m.Post})))
const storageKey='kimvoice.draft.v1'
function initial():Draft{
  try{const value=localStorage.getItem(storageKey);if(value)return JSON.parse(value)}
  catch{ /* Fall back to the database project list. */ }
  return {project:blank()}
}

function App(){
  const [english,language]=useState(localStorage.lang==='en')
  const t=(id:string,en:string)=>english?en:id
  const [light,theme]=useState(localStorage.theme!=='dark')
  const [quick,setQuick]=useState<QuickDraft>({language:english?'en':'id',natural:true,voice:''})
  const [page,go]=useState(hashPage())
  useEffect(()=>{
    const onHash=()=>go(hashPage())
    window.addEventListener('hashchange',onHash)
    return ()=>window.removeEventListener('hashchange',onHash)
  },[])
  useEffect(()=>{
    if(page in hashPages||hashPage()!=='home')
      history.replaceState(null,'',location.pathname+location.search+(hashPages[page as keyof typeof hashPages]??''))
  },[page])
  const [transcript,setTranscript]=useState('')
  function openTranscript(id=''){setTranscript(id);go('transcripts')}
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
    ['post','M9 18V5l12-3v13M9 18a3 3 0 1 1-3-3h3m12 0a3 3 0 1 1-3-3h3','Jingle Studio'],
    ['pitch','M3 17h6v-4H3zM10 11h6V7h-6zM17 16h5v-4h-5z','Vocal Editor'],
    ['motion','M3 4h18v16H3zM9 8l7 4-7 4Z','Motion Studio'],
    ['evaluation','M2 16h3V8H2zm7 0h3V4H9zm7 0h2v-5h-2z',t('Evaluasi suara','Voice evaluation')],
    ['transcripts','M5 3h14v18H5zM8 8h8M8 12h8M8 16h5',t('Transkripsi','Transcription')],
    ['developer','M8 6l-6 6 6 6M16 6l6 6-6 6M14 3l-4 18','Developer'],
    ['settings','M4 6h16M4 18h16M9 3v6m6 6v6',t('Pengaturan','Settings')]
  ]
  const kindNames:Record<string,string>={
    pitch:'Vocal Editor',pitch_split:'Demucs',pitch_enhance:'Vocal Enhance',pitch_master:'Vocal Master',music:'ACE Music',music_swap:'Singing VoiceSwap',vocal:'WORLD',vocal_review:'ASR · Lyrics',sing:'AI Singing',post_mix:'Jingle Studio',post_assist:'Mix Assist',
    clone_scan:t('Analisis referensi','Reference scan'),clone_build:t('Kloning multi-referensi','Multi-reference clone'),
    transcript:t('Transkripsi','Transcription'),tool:t('Alat audio','Audio tool'),comparison:t('Perbandingan A/B','A/B comparison'),takes:t('Variasi','Takes'),voice:t('Profil suara','Voice profile'),training:t('Pelatihan','Training'),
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
  function openTool(id:string){
    setToolJob(id)
    go('tools')
  }
  function navigate(id:string){
    document.getElementById('studio-menu')?.hidePopover?.()
    if(id==='transcripts')setTranscript('')
    if(id==='tools')setToolJob('')
    go(id)
  }
  const tabButton=([id,path,name]:string[])=><button key={id} aria-current={id===page?'page':undefined}
    onClick={()=>navigate(id)}>
    <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" fill="none" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={path}/></svg>
    {name}{id==='jobs'&&active.length>0&&<b>{active.length}</b>}
  </button>
  const primaryTabs=['home','edit','voices','tools','projects','jobs']
  return <div className="shell">
    <div className="engineStrip"><i className={online?'live':''}/>{online?'OmniVoice':t('Menghubungkan…','Connecting…')}
      <span>CPU</span> {lib.rate/1000} kHz</div>
    <nav className="studioNav" aria-label={t('Ruang kerja','Workspace')}>
      <button className="brand" onClick={()=>go('home')}>
        <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true" fill="currentColor">
          {[2,4,6,4,2].map((n,i)=>Array.from({length:n},(_,j)=><circle key={i+'-'+j} r="1.95" cx={4+i*5.5} cy={15+(j-(n-1)/2)*5}/>))}
        </svg>KimVoice</button>
      <div className="links">{primaryTabs.map(key=>tabButton(tabs.find(([id])=>id===key)!))}</div>
      <div className="utilities">
        <button onClick={()=>language(!english)}>{english?'ID':'EN'}</button>
        <button aria-label={t('Tema','Theme')} onClick={()=>theme(!light)}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">
            {light?<path d="M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z"/>:<><circle cx="12" cy="12" r="4"/><path d="M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4"/></>}
          </svg>
        </button>
        <button className="newProject primary" aria-label={t('Proyek baru','New project')} onClick={()=>open(blank())}>＋<span>{t('Proyek baru','New project')}</span></button>
        <button popoverTarget="studio-menu" aria-label="Menu"><svg width="19" height="19" viewBox="0 0 20 20" stroke="currentColor" strokeWidth="1.7"><path d="M2 5h16M2 10h16M2 15h16"/></svg></button>
      </div>
      <div id="studio-menu" popover="auto">
        <div className="mobileLinks">{tabs.filter(([id])=>primaryTabs.includes(id)).map(tabButton)}</div>
        {tabs.filter(([id])=>!primaryTabs.includes(id)).map(tabButton)}
        {video&&<a href={video} target="_blank" rel="noreferrer">KimvidGen ↗</a>}
      </div>
    </nav>
    <main className={player?'playing':''}>
      {message&&<div role="alert" className="row notice"><span className="grow">{message}</span><button onClick={()=>notify('')}>×</button></div>}
      {current&&page!=='jobs'&&<button className="status" onClick={()=>go('jobs')}>{current.title} · {states[current.state]}{current.kind!=='music'&&<> · {current.progress}/{current.total}</>}</button>}
      {page==='home'&&<Dashboard openTool={openTool} lib={lib} jobs={jobs} t={t}
        draft={quick} change={setQuick} busy={busy||!online||active.some(j=>j.id===pending.current)}
        edit={open} generate={generate} go={navigate} load={load} listen={listen} resume={p.scenes.some(s=>!!s.text)}/>}
      {page==='pitch'&&<Suspense fallback={<progress/>}><PitchEditor voices={lib.voices} jobs={jobs} t={t}/></Suspense>}
      {page==='motion'&&<Suspense fallback={<progress/>}><MotionStudio jobs={jobs} t={t}/></Suspense>}
      {page==='post'&&<Suspense fallback={<progress/>}><Post jobs={jobs} voices={lib.voices} t={t}/></Suspense>}
      {page==='edit'&&<Editor hasVox={!!lib.providers?.includes('voxcpm2')} hasLaras={!!lib.providers?.includes('laras')} submit={submit} refreshKey={jobs.filter(j=>j.kind==='takes'||j.kind==='render').reduce((n,j)=>n+j.progress+(j.state==='done'?1:0),0).toString()} key={editorVersion} p={p} patch={patch} voices={lib.voices} t={t} generate={generate} save={save} busy={busy||!online}/>}
      {page==='voices'&&<Voices refresh={refresh} library={lib} t={t} submit={submit} useVoice={voice=>{patch({provider:"omnivoice",scenes:p.scenes.map(x=>({...x,voice}))});go('edit')}}/>}
      {page==='projects'&&<Projects items={lib.projects} video={video} t={t} open={open} load={load}/>}
      {page==='jobs'&&<section><h2>{t('Antrean & riwayat','Queue & history')}</h2>
        {!jobs.length&&<p>{t('Belum ada proses.','No jobs yet.')}</p>}
        {jobs.map(j=><article key={j.id}>
          <div className="row"><strong className="grow">{j.title}</strong><small>{states[j.state]}{j.kind!=='music'&&<> · {j.progress}/{j.total}</>}</small>
          {active.includes(j)&&j.kind!=='music'&&<button onClick={()=>api('cancel/'+j.id,{})}>{t('Batalkan','Cancel')}</button>}
          {['failed','cancelled'].includes(j.state)&&<button onClick={()=>submit(api('retry/'+j.id,{}))}>{t('Ulangi','Retry')}</button>}
          {j.state==='done'&&['render','takes'].includes(j.kind)&&<>
            <button onClick={async()=>open((await api<Render>('jobs/'+j.id)).payload.project)}>{t('Salin naskah','Copy script')}</button>
            {j.kind==='render'&&<button className="primary" onClick={()=>listen(j.id)}>▶ {t('Buka hasil','Open result')}</button>}</>}
          {(j.kind==='transcript'||j.kind==='analysis')&&<button onClick={()=>openTranscript(j.parent||j.id)}>{t('Buka transkrip','Open transcript')}</button>}
          {['post_mix','post_assist','vocal','vocal_review','sing','music','music_swap'].includes(j.kind)&&<button onClick={()=>go('post')}>Jingle Studio</button>}
          {j.state==='done'&&j.kind==='tool'&&<button onClick={()=>openTool(j.id)}>{t('Buka di Studio audio','Open in Audio studio')}</button>}
          {j.state==='done'&&j.kind==='render'&&<button onClick={async()=>{
            await api('assets/render/'+j.id,{});setToolJob('');go('tools')
          }}>{t('Salin ke pustaka aset','Copy to asset library')}</button>}
          {j.state==='done'&&['voice','training','clone_build'].includes(j.kind)&&<button onClick={()=>go('voices')}>{t('Lihat profil','Library')}</button>}
          </div>
          {j.state==='done'&&['clone_scan','clone_build'].includes(j.kind)&&<CloneResult job={j} t={t} submit={submit}/>}
          {j.kind==='comparison'&&j.state==='done'&&<Comparison id={j.id} t={t}/>}
          <small>{kindNames[j.kind]??j.kind} · {new Date(j.created).toLocaleString()}</small>
          {active.includes(j)&&(j.kind==='music'?<JobProgress job={j} t={t}/>:<progress max={j.total} value={j.progress}/>)}
          {j.error&&<p role="alert">{j.error}</p>}
        </article>)}</section>}
      {page==='evaluation'&&<Evaluation jobs={jobs} t={t} states={states} providers={lib.providers||[]}/>}
      {page==='transcripts'&&<Transcripts t={t} jobs={jobs} target={transcript} states={states}/>}
      {page==='tools'&&<AudioTools openTranscript={()=>openTranscript()} t={t} jobs={jobs} voices={lib.voices} target={toolJob}/>}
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
