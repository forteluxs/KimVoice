import {useEffect,useRef,useState} from 'react'
import {api,media,root} from './api'
import {ShortSummary} from './Transcripts'
import {Captions,type Cue} from './Captions'
import type {Job,Translate,Voice} from './model'

import {Inspector,RepairPreview,type Inspection,type Repair} from './Inspector'
import {VoiceSwap,SwapComparison,defaults,type SwapMetrics} from './VoiceSwap'

type ToolsConfig={formats:string[],isolate:boolean,voiceswap:boolean}
type Asset={repair?:Repair,source?:string,target_voice?:string,swap?:SwapMetrics,id:string,revision:number,name:string,duration:number,video?:boolean,category?:string,archived?:boolean,favorite?:boolean,format?:string}
type Result={payload:{request:{source:string}},result:{inspection?:Inspection,assets?:string[],cues?:Cue[]}}
type Props={openTranscript:()=>void,t:Translate,voices:Voice[],jobs:Job[],target?:string}
const capabilities=['inspect','voiceswap','transcribe','isolate','enhance','change','dub','convert'] as const
type Action=typeof capabilities[number]

export function AudioTools({t,jobs,voices,target,openTranscript}:Props){
  const [rows,list]=useState<Asset[]>([])
  const [id,select]=useState('')
  const [message,note]=useState('')
  const [working,lock]=useState(false)
  const [query,search]=useState('')
  const [filter,filterBy]=useState('all')
  const [job,watch]=useState(target??'')
  const [result,show]=useState<Result>()
  const [config,configure]=useState<ToolsConfig>()
  const labels:Record<string,string>={recording:t('Rekaman','Recording'),music:t('Musik','Music'),effect:t('Efek','Effects'),production:t('Produksi','Production')}
  const active=jobs.find(j=>j.id===job)
  const selected=rows.find(x=>x.id===id)
  const options=rows.filter(x=>x.name.toLowerCase().includes(query.toLowerCase())&&
    (filter==='archived'?x.archived:!x.archived&&(filter==='all'||(filter==='favorite'?x.favorite:(x.category??'recording')===filter))))
  useEffect(()=>{
    let live=true
    Promise.all([api<Asset[]>('assets'),api<ToolsConfig>('tools')]).then(([data,c])=>{
      if(!live)return
      configure(c);list(data);select(k=>k||data.find(x=>!x.archived)?.id||'')
    }).catch(e=>note(String(e)))
    return ()=>{live=false}
  },[])
  useEffect(()=>{
    if(!job||active?.state!=='done')return
    let live=true
    Promise.all([api<Result>('jobs/'+job),api<Asset[]>('assets')]).then(([detail,assets])=>{
      if(!live)return
      list(assets);show(detail);select(detail.result.assets?.[0]??detail.payload.request.source)
      search('');filterBy('all')
    }).catch(e=>note(String(e)))
    return ()=>{live=false}
  },[job,active?.state])
  async function perform(action:()=>Promise<void>){
    lock(true);note('')
    try{await action()}catch(e){note(String(e))}finally{lock(false)}
  }
  function upload(file:File){
    const body=new FormData();body.append('file',file)
    void perform(async()=>{
      const asset=await api<Asset>('assets',body)
      list(old=>[asset,...old]);select(asset.id);filterBy('all');search('')
    })
  }
  function update(asset:Asset,changes:Partial<Asset>){
    const {name,category,favorite,archived}={...asset,...changes}
    void perform(async()=>{
      const fresh=await api<Asset>('assets/'+asset.id+'?revision='+asset.revision,{name,category,favorite,archived},'PUT')
      list(old=>old.map(a=>a.id===fresh.id?fresh:a))
    })
  }
  const pending=!!job&&(!active||['queued','running','stopping'].includes(active.state))
  return <div className="lab">
    <header><div className="grow"><small>KimVoice / {t('Produksi lokal','Local production')}</small>
      <h1>{t('Studio audio','Audio studio')}</h1></div>
      <button onClick={openTranscript}>{t('YouTube & audio panjang','YouTube & long audio')} ↗</button>
      <label className="importAudio">{working?'…':t('＋ Impor audio atau video','＋ Import audio or video')}
        <input disabled={working} type="file" accept="audio/*,video/*" onChange={e=>{const f=e.target.files?.[0];if(f)upload(f);e.target.value=''}}/></label></header>
    {message&&<p role="alert">{message}</p>}
    {pending&&<section><div className="row"><strong className="grow">{active?.title||'…'}</strong>
      <button onClick={()=>api('cancel/'+job,{})}>{t('Batalkan','Cancel')}</button></div>
      <progress max={active?.total||1} value={active?.progress||0}/></section>}
    {active?.error&&<p role="alert">{active.error}</p>}
    {result?.result.assets&&<div className="row toolbar"><small>{t('Hasil terbaru','Latest output')}</small>
      {result.result.assets.map(k=><button key={k} onClick={()=>select(k)}>{rows.find(x=>x.id===k)?.name}</button>)}</div>}
    <div className="labgrid">
      <aside className="panel">
        <h2>{t('Pustaka aset','Asset library')} · {options.length}</h2>
        <small>64 MiB · 10 {t('menit','min')} · WAV 24 kHz</small>
        <input type="search" aria-label={t('Cari aset','Search assets')} value={query} onChange={e=>search(e.target.value)} placeholder={t('Cari aset…','Find an asset…')}/>
        <select aria-label={t('Filter aset','Asset filter')} value={filter} onChange={e=>filterBy(e.target.value)}>
          {Object.entries({all:t('Semua','All'),favorite:t('Favorit','Favorites'),...labels,archived:t('Arsip','Archived')}).map(([k,v])=><option key={k} value={k}>{v}</option>)}
        </select>
        <div className="assetList">{options.map(a=><button key={a.id} className={a.id===id?'active':''} onClick={()=>select(a.id)}>
          <span>{a.favorite?'★ ':''}{a.name}</span><small>{(a.duration/1000).toFixed(1)}s</small></button>)}</div>
      </aside>
      {selected?<div className="station" key={selected.id}>
        <section><div className="row"><h2 className="grow">{selected.name}</h2>
          <button disabled={working} aria-label={t('Favorit','Favorite')} aria-pressed={!!selected.favorite} onClick={()=>update(selected,{favorite:!selected.favorite})}>{selected.favorite?'★':'☆'}</button>
          <a href={root+'assets/'+id+'/download'} download>↓ {(selected.format??'wav').toUpperCase()}</a></div>
          <div className="row toolbar"><button disabled={working} onClick={()=>{const name=prompt(t('Nama aset','Asset name'),selected.name)?.trim();if(name)update(selected,{name})}}>{t('Ganti nama','Rename')}</button>
            <select disabled={working} aria-label={t('Kategori','Category')} value={selected.category??'recording'} onChange={e=>update(selected,{category:e.target.value})}>
              {Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
            <button disabled={working} onClick={()=>update(selected,{archived:!selected.archived})}>{selected.archived?t('Pulihkan','Restore'):t('Arsipkan','Archive')}</button></div>
          <small>{(selected.duration/1000).toFixed(3)}s · {selected.video?t('Video sumber','Video source'):'Mono'} · 24 kHz</small>
        </section>
        {!selected.archived&&<Station asset={selected} voices={voices} t={t} config={config} busy={working||pending}
          report={(result?.result.assets?.[0]??result?.payload.request.source)===id?result?.result.inspection:undefined}
          transcript={result?.payload.request.source===id?result.result.cues:undefined}
          run={body=>void perform(async()=>{show(undefined);watch(await api<string>('tools',body))})}/>}
      </div>:<section className="labempty"><h2>{t('Mulai dengan satu rekaman','Start with a recording')}</h2>
        <p>{t('Impor audio atau video, atau simpan VO dari Antrean & riwayat ke pustaka aset.','Import media or add a render from Queue & history to your library.')}</p></section>}
    </div>
  </div>
}

type StationProps={
  asset:Asset, t:Translate, voices:Voice[], busy:boolean, run:(body:object)=>void,
  config?:ToolsConfig,report?:Inspection,transcript?:Cue[]
}
function Station({asset,t,voices,busy,run,config,report,transcript}:StationProps){
  const [revision,setRevision]=useState(0)
  const [action,choose]=useState<Action>(report?'inspect':'transcribe')
  useEffect(()=>{if(report)choose('inspect')},[report])
  const [swap,setSwap]=useState(defaults)
  const [voice,pick]=useState('')
  const [language,lang]=useState('id')
  const [shift,pitch]=useState(-3)
  const [keep,preserve]=useState(true)
  const [adaptive,adapt]=useState(false)
  const [level,reduce]=useState(12)
  const [format,convert]=useState('mp3')
  const [verify,verifySpeech]=useState(true)
  const [steps,quality]=useState(16)
  const player=useRef<HTMLAudioElement>(null)
  const stop=useRef<number|null>(null)
  const [active,select]=useState(asset.id)
  const resume=useRef({time:0,play:false})
  function switchTo(key:string){
    const audio=player.current
    if(!audio||key===active)return
    if(audio.readyState)resume.current={time:audio.currentTime,play:!audio.paused}
    stop.current=null
    select(key)
  }
  function playRange(start:number,end:number){
    const audio=player.current
    if(!audio)return
    const from=Math.max(0,start-.5)
    audio.currentTime=from
    stop.current=end+.6
    void audio.play()
  }
  function preview(c:Cue){
    const audio=player.current
    if(!audio)return
    audio.currentTime=c.start/1000;stop.current=c.end/1000;void audio.play()
  }
  const labels={
    inspect:'Voice Inspector',voiceswap:'VoiceSwap',transcribe:t('Transkripsi','Transcribe'),isolate:t('Pisahkan vokal','Isolate vocals'),
    enhance:t('Jernihkan','Enhance'),change:t('Ubah suara','Voice changer'),dub:'Dubbing',convert:t('Konversi','Convert')
  }
  const needsVoice=action==='dub'||action==='voiceswap'
  const ready=action==='voiceswap'?!!(voice&&config?.voiceswap&&(!swap.isolate||config.isolate)):
    action==='dub'?!!(revision&&voice):action==='change'?shift!==0:action==='isolate'?config?.isolate:true
  return <>
    <section className="panel">
      {asset.format==='mp4'&&<video controls preload="metadata" src={root+'assets/'+asset.id+'/download'} style={{width:'100%',maxHeight:'42vh',background:'#111',borderRadius:10}}/>}
      {asset.swap&&asset.source&&<SwapComparison t={t} metrics={asset.swap} id={asset.id} source={asset.source}
        active={active} switchTo={switchTo} name={voices.find(v=>v.id===asset.target_voice)?.name}/>}
      {asset.repair&&asset.source&&<RepairPreview info={asset.repair} t={t} original={active===asset.source}
        switchTo={before=>switchTo(before?asset.source!:asset.id)} play={playRange}/>}
      <audio controls preload="metadata" ref={player} src={media(active)} onLoadedMetadata={e=>{
        const audio=e.currentTarget
        if(resume.current.time)audio.currentTime=Math.min(resume.current.time,audio.duration)
        if(resume.current.play)void audio.play().catch(()=>{})
      }} onTimeUpdate={e=>{
        if(stop.current!==null&&e.currentTarget.currentTime>=stop.current){e.currentTarget.pause();stop.current=null}
      }} onPause={()=>{stop.current=null}}/>
      {action==='inspect'&&report&&<Inspector t={t} report={report} busy={busy} play={playRange}
        repair={starts=>run({action:'repair',source:asset.id,repair_starts:starts})}/>}
      <div className="toolset">{capabilities.map(k=><button key={k} aria-pressed={action===k} className={action===k?'active':''} onClick={()=>choose(k)}>{labels[k]}</button>)}</div>
      {action==='inspect'&&<small>{t('Pindai aset terpilih untuk klik, kresek, clipping, dan desis. Sumber tetap utuh.','Scan the selected asset for clicks, crackle, clipping and hiss. The source stays intact.')}</small>}
      {(action==='transcribe'||action==='dub')&&<label>{t('Bahasa ucapan','Speech language')}
        <select value={language} onChange={e=>lang(e.target.value)}><option value="id">Indonesia</option><option value="en">English</option><option value="auto">Auto</option></select>
      </label>}
      {action==='transcribe'&&<small>{t('Whisper lokal. Tinjau transkrip sebelum menyimpan subtitle.','Local Whisper. Review the transcript before saving captions.')}</small>}
      {action==='isolate'&&<p>{config?.isolate?t('Demucs menghasilkan dua aset terpisah, vokal dan latar.','Demucs creates separate vocal and background assets.'):t('Pasang model dengan bash setup-isolation.sh lalu muat ulang.','Run bash setup-isolation.sh and reload.')}</p>}
      {action==='enhance'&&<label className="check"><input type="checkbox" checked={adaptive} onChange={e=>adapt(e.target.checked)}/>
        {t('Restorasi klik dan derau adaptif','Click restoration and adaptive denoising')}</label>}
      {action==='enhance'&&<label>{t('Reduksi derau','Noise reduction')} · {level} dB
        <input type="range" min={1} max={30} value={level} onChange={e=>reduce(+e.target.value)}/></label>}
      {action==='change'&&<>
        <label>{t('Pergeseran nada','Pitch shift')} · {shift} st<input type="range" min={-9} max={9} step={.5} value={shift} onChange={e=>pitch(+e.target.value)}/></label>
        <label className="check"><input type="checkbox" checked={keep} onChange={e=>preserve(e.target.checked)}/>{t('Pertahankan formant','Preserve formants')}</label>
        <small>{t('Mengubah nada rekaman. Untuk profil suara lain, pilih VoiceSwap.','Shifts recorded pitch. Choose VoiceSwap for another voice profile.')}</small>
      </>}
      {needsVoice&&<label>{t('Profil suara','Voice profile')}<select value={voice} onChange={e=>pick(e.target.value)}>
          <option value="">{t('Pilih profil','Choose profile')}</option>
          {voices.filter(v=>!v.archived).map(v=><option key={v.id} value={v.id}>{v.name}</option>)}</select></label>}
      {action==='voiceswap'&&<VoiceSwap t={t} value={swap} set={setSwap} voice={voice}
        available={!!config?.voiceswap} isolation={!!config?.isolate}/>}
      {action==='dub'&&<>
        <p>{t('Simpan subtitle di bawah. Teks setiap baris dibaca sesuai waktunya dan menggantikan seluruh audio.','Save captions below. Timed speech replaces the entire soundtrack.')} · {asset.video?'MP4':'WAV'}</p>

        <label className="check"><input type="checkbox" checked={verify} onChange={e=>verifySpeech(e.target.checked)}/>{t('Cek kata dengan Whisper dan coba ulang sekali (lebih lambat)','Check words with Whisper and retry once (slower)')}</label>
        <label>{t('Langkah','Steps')} · {steps}<input type="range" min={4} max={64} value={steps} onChange={e=>quality(+e.target.value)}/></label>
      </>}
      {action==='convert'&&<label>{t('Format audio','Audio format')}<select value={format} onChange={e=>convert(e.target.value)}>
        {config?.formats.map(f=><option key={f} value={f}>{f.toUpperCase()}</option>)}</select></label>}
      <button className="primary" disabled={busy||!ready} onClick={()=>run({action,source:asset.id,language,
        ...(action==='voiceswap'?swap:{}),voice:needsVoice?voice:null,revision:revision||null,steps,verify_speech:action==='dub'&&verify,semitones:shift,preserve_formants:keep,reduction:level,adaptive:action==='enhance'&&adaptive,format})}>
        {t('Proses','Run')} · {labels[action]}</button>
    </section>
    {transcript&&<section><ShortSummary t={t} cues={transcript} seek={preview}/></section>}
    <Captions id={asset.id} duration={asset.duration} t={t} setRevision={setRevision} preview={preview} transcript={transcript}/>
  </>
}
