import {useEffect,useRef,useState} from 'react'
import type {Job,Translate,Voice} from '../model'
import {api,media} from '../api'
import {initial,jingleMaster,place,type Asset,type Draft,type Mix} from './model'
import {JobProgress} from './JobProgress'
import {masterTake} from './song'
import {Music} from './Music'
import {insertMusic} from './music'
import {Singer} from './Singer'
import {Timeline} from './Timeline'
import {Mastering} from './Mastering'
import {Advice,type AdviceReport} from './Advice'
import {Master,type Report} from './Master'
import {preview} from './preview'
import {fitsTimeline,type MixerConfig} from './automation'
import {useHistory} from './history'
import {Recovery} from './Recovery'
import {Library,useLibrary} from '../sfx/Library'
import {read,wav} from '../sfx/audio'
import type {Sound} from '../sfx/plan'
import {insertEffect} from './effects'
import {importAsset,watchImports} from './library'

export function Post({jobs,voices,t}:{jobs:Job[],voices:Voice[],t:Translate}){
  const [config,configure]=useState<MixerConfig>()
  const lib=useLibrary()
  const timeline=useRef<HTMLDivElement>(null)
  const meters=useRef(new Map<number,HTMLMeterElement>())
  useEffect(()=>{
    api<MixerConfig>('post/mixer').then(configure).catch(()=>{}) // Older servers use the original timeline.
  },[])
  const h=useHistory(),{mix,score}=h.draft
  const [imports,refresh]=useState(0)
  useEffect(()=>watchImports(()=>refresh(n=>n+1)),[])
  const [assets,list]=useState<Asset[]>([]),[picked,pick]=useState('')
  const [selected,select]=useState([0,0]),[position,seek]=useState(0)
  const [playing,play]=useState(false),ctx=useRef<AudioContext|null>(null)
  const [error,warn]=useState(''),[pending,wait]=useState(false)
  const [unavailable,offline]=useState(false)
  const [master,show]=useState<{id:string,report:Report|AdviceReport,payload:Mix}>()
  const [target,view]=useState('')
  const [legacy,showLegacy]=useState(false)
  const [ticket,trackJob]=useState(()=>sessionStorage.getItem('music.pending')||'')
  const completion=jobs.find(j=>j.id===ticket&&['done','failed','cancelled'].includes(j.state))
  const recent=jobs.filter(j=>['sing','vocal','vocal_review','post_mix','post_assist','music','music_swap'].includes(j.kind))
  const done=recent.filter(j=>j.state==='done')
  const finished=jobs.filter(j=>j.state==='done'&&
    ['sing','vocal','music','music_swap','pitch','pitch_split','pitch_enhance','render'].includes(j.kind)
  ).map(j=>j.id).join(',')
  const exports=done.filter(j=>j.kind==='post_mix'||j.kind==='post_assist')
  const id=target||exports[0]?.id
  const active=recent.find(j=>['running','queued','stopping'].includes(j.state))
  const asset=assets.find(a=>a.id===picked)??assets[0]
  const ms=mix.seconds*1000
  const busy=!!active||pending
  useEffect(()=>()=>{void ctx.current?.close()},[])
  useEffect(()=>{
    let current=true
    Promise.all([api<Asset[]>('post/assets'),api<Asset[]>('assets')]).then(([a,b])=>{
      if(current)list([...a,...b])
    }).catch(e=>{if(current){warn(e.message);offline(true)}})
    return ()=>{current=false}
  },[finished,imports])
  useEffect(()=>{
    show(undefined)
    if(!id)return
    let current=true
    api<{result:Report,payload:Mix}>('jobs/'+id).then(j=>{
      if(current)show({id,report:j.result,payload:j.payload})
    }).catch(e=>warn(e.message))
    return ()=>{current=false}
  },[id])
  function stop(){
    void ctx.current?.close();ctx.current=null;play(false)
    meters.current.forEach(m=>{m.value=m.min})
  }
  function edit(d:Draft){
    stop();h.change(d)
    if(!d.mix.tracks[selected[0]])select([0,0])
    seek(Math.min(position,d.mix.seconds*1000))
  }
  const change=(patch:Partial<Mix>)=>edit({score,mix:{...mix,...patch}})
  async function run(action:()=>Promise<void>){
    warn('');wait(true)
    try{await action()}catch(e){warn(String(e))}finally{wait(false)}
  }
  function submitMusic(route:string,body:unknown,auto:boolean){
    return run(async()=>{
      const key=await api<string>('post/music/'+route,body)
      sessionStorage.setItem('music.pending',key)
      sessionStorage.setItem('music.into',auto?JSON.stringify(mix):'')
      trackJob(key)
    })
  }
  useEffect(()=>{
    if(!completion)return
    if(completion.state!=='done'){trackJob('');sessionStorage.removeItem('music.pending');return}
    let live=true
    api<{result:{best:string}}>('jobs/'+completion.id).then(({result})=>{
      if(!live)return
      const a=assets.find(x=>x.id===result.best)
      if(!a)return
      pick(a.id)
      const into=sessionStorage.getItem('music.into')
      if(into){
        const next=into===JSON.stringify(mix)&&insertMusic(mix,a)
        if(next){change({tracks:next.tracks});select([next.index,0])}
        else warn(t('Hasil ada di aset. Pilih trek untuk menambahkannya.','Result saved to assets. Select a track to add it.'))
      }
      sessionStorage.removeItem('music.pending');sessionStorage.removeItem('music.into');trackJob('')
    }).catch(e=>warn(e.message))
    return ()=>{live=false}
  },[completion?.id,assets,mix,score])
  async function audition(){
    if(playing){stop();return}
    const audio=new AudioContext()
    ctx.current=audio;play(true);warn('')
    try{await preview(audio,mix,assets,position>=ms?0:position,seek,()=>{stop();seek(0)},config,meters.current)}
    catch(e){if(ctx.current===audio){stop();warn(String(e))}}
  }
  function add(a:Asset){
    warn('')
    const index=selected[0],lane=mix.tracks[index]
    if(!lane||lane.clips.length>=64){warn(t('Maksimal 64 klip per trek','Maximum 64 clips per track'));return}
    const start=position>=ms?0:position
    const clip=place(a,start,ms)
    if(clip.length<a.duration)warn(t('Klip dipangkas di akhir timeline.','Clip trimmed at timeline end.'))
    select([index,lane.clips.length])
    change({tracks:mix.tracks.map((tr,k)=>k===index?{...tr,clips:[...tr.clips,clip]}:tr)})
  }
  const latest=useRef(mix)
  latest.current=mix
  async function addEffect(sound:Sound){
    stop()
    const buffer=await read(sound)
    if(mix.tracks.length>=12&&!mix.tracks.some(tr=>tr.role==='sfx'&&tr.clips.length<64))
      throw Error('SFX · '+t('Trek penuh','Tracks full'))
    const a=await importAsset(new File([wav(buffer,.05)],sound.name+'.wav',{type:'audio/wav'}))
    list(rows=>[a,...rows.filter(row=>row.id!==a.id)]);pick(a.id)
    const next=insertEffect(mix,a,sound,position)
    if(!next||latest.current!==mix)throw Error('SFX · '+t('Mix berubah. Tambah dari aset.','Mix changed. Add from assets.'))
    select(next.selected)
    change({tracks:next.tracks})
  }
  function exportMix(spec:Mix,assist=false){
    return run(async()=>{
      stop()
      if(spec.sfx_duck&&!config?.sfx_duck)throw Error(t('Perbarui server untuk ducking SFX','Update server for SFX ducking'))
      const payload=config?.presets?spec:{...spec,mastering:undefined}
      await api(assist?'post/assist':'post/mix',payload)
      view('')
    })
  }
  function masterControls(source:Asset){
    const plain=masterTake(source,mix.lufs)
    if(!plain)return null
    const warm=config?.presets?.includes(jingleMaster.preset)&&masterTake(source,jingleMaster.lufs,jingleMaster.preset)
    return <div className="row" key={source.id}>
      {warm&&<button className="primary" disabled={busy}
        title={t('Hanya aset ini, tanpa trek lain atau referensi','Only this asset, without other tracks or reference audio')}
        onClick={()=>exportMix(warm)}>Master {jingleMaster.preset} · {warm.lufs} LUFS</button>}
      <button disabled={busy}
        title={t('Hanya aset ini, tanpa trek lain, efek, atau preset','Only this asset, without other tracks, effects or presets')}
        onClick={()=>exportMix(plain)}>{t('Ekspor aset · volume saja','Export asset · gain only')} · {plain.lufs} LUFS</button>
    </div>
  }
  async function upload(file:File){
    const a=await importAsset(file)
    list(rows=>[a,...rows.filter(row=>row.id!==a.id)]);pick(a.id)
  }
  async function template(style:string){
    const make=(name:string)=>api<Asset>('post/loop/'+name+'?bpm='+score.bpm,{})
    const music=await make(style),fx=await make('spark')
    list([music,fx,...assets]);pick(asset?.id||music.id)
    const tracks=mix.tracks.map(tr=>({...tr,clips:[...tr.clips]}))
    const bed=tracks.find(tr=>tr.role==='music'),end=tracks.find(tr=>tr.role==='sfx')
    if(bed)bed.clips.push(place(music,0,ms,true))
    if(end)end.clips.push(place(fx,ms-1000,ms))
    change({tracks})
  }
  const rollback=(fn?:()=>void)=>{stop();seek(0);select([0,0]);fn?.()}
  const templateReady=['music','sfx'].every(role=>mix.tracks.find(tr=>tr.role===role)?.clips.length===0)
  const recovery=<>
    <Recovery h={h} t={t} reset={rollback}/>
    {h.error&&<p role="alert">{t('Gagal menyimpan. Periksa ruang dan izin penyimpanan browser.','Save failed. Check browser storage space and permissions.')}</p>}
    {h.historyDamaged&&<p role="alert">{t('Versi rusak disisihkan dan akan dicadangkan saat menyimpan versi baru.','Damaged versions are hidden and will be backed up on the next snapshot.')}</p>}
  </>
  if(h.damaged)return <section className="jp"><h2>Jingle Studio</h2>{recovery}</section>
  if(unavailable)return <section className="jp"><h2>Jingle Studio</h2>
    <p role="alert">{error} · {t('Periksa server. Bila baru memperbarui KimVoice, mulai ulang backend.','Check the server. If you just updated KimVoice, restart the backend.')}</p>
    <button onClick={()=>location.reload()}>{t('Coba lagi','Retry')}</button></section>
  return <section className="jp">
    <div className="row"><h2 className="grow">Jingle Studio</h2><small>48 kHz · Stereo · CPU</small>
      {config&&<button onClick={()=>timeline.current?.scrollIntoView({block:'start'})}>Mixer ↓</button>}
      <button disabled={!h.undo} onClick={()=>rollback(h.undo)}>↶ {t('Urungkan','Undo')}</button>
      <button disabled={!h.redo} onClick={()=>rollback(h.redo)}>↷ {t('Ulangi','Redo')}</button>
      <button onClick={h.snapshot}>{t('Simpan versi','Save version')}</button>
      <select value="" aria-label={t('Versi','Versions')} onChange={e=>edit(h.versions[+e.target.value].draft)}>
        <option disabled value="">{t('Versi lokal','Local versions')} · {h.versions.length}</option>
        {h.versions.map((v,i)=><option value={i} key={v.id??i}>{v.draft.mix.title} · {v.date}</option>)}</select>
      <button onClick={()=>{h.snapshot();edit(initial);select([0,0]);seek(0)}}>＋ {t('Baru','New')}</button>
    </div>
    {recovery}
    {h.saving&&<small className="jpSaving" role="status">{t('Menyimpan perubahan…','Saving changes…')}</small>}
    <Music {...{voices,t,assets,asset,jobs,busy,pick}} seconds={mix.seconds} submit={submitMusic} masterControls={masterControls}/>
    {active&&<JobProgress job={active} t={t}/>}
    {(error||recent[0]?.error)&&<p role="alert">{error||recent[0].error}</p>}
    <div className="jpBox" ref={timeline} style={{scrollMarginTop:80}}
      onPointerDownCapture={e=>{
        if(e.isPrimary&&e.target instanceof Element&&e.target.matches('input[type=range],.jpEnvelope button'))h.begin()
      }}
      onLostPointerCapture={h.finish} onPointerUpCapture={h.finish} onPointerCancelCapture={h.finish}>
      <div className="row">
        <input aria-label={t('Judul','Title')} className="grow" value={mix.title} maxLength={150} onChange={e=>change({title:e.target.value})}/>
        <select aria-label={t('Durasi','Duration')} value={mix.seconds} onChange={e=>change({seconds:+e.target.value})}>
          {[15,30,60].map(s=><option key={s} disabled={!fitsTimeline(mix,s)} value={s}>{s} s</option>)}
        </select>
      </div>
      <div className="row">
        <label>{t('Impor stereo','Import stereo')}<input type="file" accept="audio/*" disabled={pending} onChange={e=>{
          const f=e.target.files?.[0];if(f)void run(()=>upload(f));e.target.value=''
        }}/></label>
        <label className="grow">{t('Aset & vokal hasil AI','Assets & AI vocals')}<select value={asset?.id||''} onChange={e=>pick(e.target.value)}>
          {!assets.length&&<option>—</option>}
          {assets.map(a=><option key={a.id} value={a.id}>{a.name} · {(a.duration/1000).toFixed(2)} s {a.bpm?' · ~'+a.bpm+' BPM':''}</option>)}</select></label>
        {asset&&<audio controls preload="none" src={media(asset.id)}/>}
        {asset&&masterControls(asset)}
        {asset?.score&&<button onClick={()=>{edit({mix,score:asset.score!});showLegacy(true)}}>{t('Buka nada','Load notes')}</button>}
        <button className="primary" disabled={!asset||!mix.tracks[selected[0]]||pending} onClick={()=>add(asset)}>＋ {t('Ke trek','To track')} {selected[0]+1}</button>
      </div>
      <div className="row">
        <button className="primary" onClick={audition}>{playing?'Ⅱ':'▶'} {t('Pratinjau','Preview')}</button>
        <output>{(position/1000).toFixed(2)} s</output>
        <input className="grow" aria-label={t('Kursor','Playhead')} type="range" min="0" max={ms} value={position} onChange={e=>{stop();seek(+e.target.value)}}/>
        <small>{t('FX, compressor, ducking & mastering saat ekspor','FX, compressor, ducking & mastering on export')}</small>
      </div>
      <details><summary>Smart SFX · {lib.kit.length+lib.local.length}</summary>
        <Library lib={lib} t={t} disabled={busy} action={t('Ke trek SFX','To SFX track')+' · '+(position/1000).toFixed(3)+' s'} apply={addEffect}/>
      </details>
      <Timeline meters={meters.current} seek={n=>{stop();seek(n)}} {...{config,mix,assets,position,selected,select,change,t}}/>
      {config?.presets?.length&&<Mastering {...{mix,assets,change,t}} presets={config.presets}/>}
      <div className="row">
        {config?.sfx_duck&&<label>Ducking SFX · {mix.sfx_duck??0} dB<input type="range" min={0} max={24} value={mix.sfx_duck??0} onChange={e=>change({sfx_duck:+e.target.value})}/></label>}
        <label>Ducking · {mix.duck} dB<input type="range" min={0} max={24} value={mix.duck} onChange={e=>change({duck:+e.target.value})}/></label>
        <label>Master · {mix.lufs} LUFS<input type="range" min={-24} max={-10} value={mix.lufs} onChange={e=>change({lufs:+e.target.value})}/></label>
        <button className="primary" disabled={busy||!mix.title.trim()||!mix.tracks.some(tr=>tr.clips.length)} onClick={()=>exportMix(mix)}>{t('Ekspor mix & stem','Export mix & stems')} ↗</button>
        {config?.assist&&<button disabled={busy||!mix.title.trim()||!mix.tracks.some(tr=>tr.clips.length)}
          onClick={()=>exportMix(mix,true)}>Mix Assist · A/B</button>}
        {exports.length>0&&<select aria-label={t('Riwayat ekspor','Export history')} value={id} onChange={e=>view(e.target.value)}>
          {exports.map(j=><option value={j.id} key={j.id}>{j.kind==="post_assist"?"A/B · ":""}{j.title} · {j.id.slice(0,8)}</option>)}</select>}
        {master&&<button onClick={()=>edit({mix:master.payload,score})}>{t('Muat mix','Load mix')}</button>}
      </div>
    </div>
    {master&&'suggested' in master.report&&<Advice report={master.report} original={master.payload} t={t}
      apply={()=>{if('suggested' in master.report)edit({mix:master.report.suggested,score})}}/>}
    {master&&<Master key={master.id} id={master.id} report={master.report} t={t}/>}
    <details className="jpLegacy" open={legacy} onToggle={e=>showLegacy(e.currentTarget.open)}>
      <summary>{t('Proyek lama · Editor nada dan loop','Legacy projects · Note editor and loops')}</summary>
      {legacy&&<>
        <p>{t('PSOLA dan WORLD bisa terdengar sintetis. Gunakan ACE Music di atas untuk membuat lagu baru.','PSOLA and WORLD can sound synthetic. Use ACE Music above for new songs.')}</p>
        <Singer {...{score,t,voices,busy,assets,run,jobs}} update={score=>edit({score,mix})}
          submit={()=>run(async()=>{await api('post/sing',score)})}/>
        <div className="row">
        <small>{templateReady?t('Tambahkan template','Add template'):t('Template perlu trek musik dan SFX kosong','Templates need empty music and SFX tracks')}</small>
        {['Pulse','Soft'].map(style=><button disabled={pending||!templateReady} key={style} onClick={()=>run(()=>template(style.toLowerCase()))}>＋ {style}</button>)}
        </div>
      </>}
    </details>
  </section>
}
