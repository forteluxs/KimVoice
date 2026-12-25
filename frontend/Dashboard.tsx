import {useRef,useState} from 'react'
import {media} from './api'
import {PixelWaves,VoiceArt} from './SoundArt'
import type {Job,Library,ProjectRef,Translate,Voice} from './model'

type Props={
  lib:Library, jobs:Job[], t:Translate, go:(page:string)=>void,
  load:(item:ProjectRef)=>void, listen:(id:string)=>void, resume:boolean,openTool:(id:string)=>void
}

function VoicePreview({voices,t,open}:{voices:Voice[],t:Translate,open:()=>void}){
  const [index,pick]=useState(0)
  const [playing,setPlaying]=useState(false)
  const [failed,fail]=useState(false)
  const player=useRef<HTMLAudioElement>(null)
  const voice=voices[index]??voices[0]
  function step(delta:number){
    player.current?.pause()
    setPlaying(false)
    fail(false)
    pick((index+delta+voices.length)%voices.length)
  }
  function toggle(){
    const audio=player.current
    if(!audio)return
    if(!audio.paused){audio.pause();return}
    fail(false)
    void audio.play().catch(()=>{if(player.current===audio)fail(true)})
  }
  return <div className={'audition'+(playing?' sounding':'')}>
    <VoiceArt/>
    <div className="row spread">
      <button className="collection" onClick={open}>{t('Profil suara','Voice profiles')} · {voices.length} ↗</button>
      {voices.length>1&&<div className="row">
        <button aria-label={t('Suara sebelumnya','Previous voice')} onClick={()=>step(-1)}>←</button>
        <button aria-label={t('Suara berikutnya','Next voice')} onClick={()=>step(1)}>→</button>
      </div>}
    </div>
    {voice?<div className="sample">
      <audio key={voice.id} ref={player} preload="none" src={media(voice.id)}
        onPlaying={()=>setPlaying(true)} onPause={()=>setPlaying(false)} onEnded={()=>setPlaying(false)}/>
      <button className="playSample" onClick={toggle} aria-label={playing?t('Jeda','Pause'):t('Putar contoh','Play sample')}>
        <svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor">
          <path d={playing?'M5 4h5v16H5zM14 4h5v16h-5z':'M6 3L21 12L6 21Z'}/>
        </svg>
      </button>
      <div className="grow" aria-live="polite"><strong>{voice.name}</strong>
        <span>{failed?t('Gagal memutar. Cek pustaka suara.','Playback failed. Check the library.'):t('Pratinjau suara','Voice preview')}</span></div>
    </div>:<button onClick={open}>{t('Tambahkan profil pertama','Add your first profile')} ↗</button>}
  </div>
}

export function Dashboard({lib,jobs,t,go,load,listen,resume,openTool}:Props){
  const audio=jobs.filter(j=>j.kind==='render'&&j.state==='done')
  const date=new Intl.DateTimeFormat(t('id-ID','en-GB'),{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})
  const groups=[
    {page:'projects',title:t('Proyek','Projects'),items:lib.projects,
      icon:'M5 3h9l5 5v13H5ZM14 3v6h5M9 13h6m-6 4h4'},
    {page:'jobs',title:t('Hasil audio','Audio renders'),items:audio,
      icon:'M3 10v4m4-8v12m5-15v18m5-14v10m4-7v4'},
    {page:'tools',title:t('Studio audio','Audio studio'),items:jobs.filter(j=>j.kind==='tool'&&j.state==='done'),
      icon:'M4 8v8M12 3v18M20 8v8M8 5v14M16 5v14'}
  ]
  function visit(item:Job|ProjectRef){
    if(!('kind' in item))load(item)
    else if(item.kind==='tool')openTool(item.id)
    else listen(item.id)
  }
  return <>
    <div className="welcome">
      <PixelWaves/>
      <h1>{t('Studio','Voice')} <em>{t('suara','studio')}</em></h1>
      <p>{t('Ubah naskah jadi narasi, buat profil suara, atau ganti suara dalam video.','Turn scripts into narration, create voice profiles, or swap voices in video.')}</p>
      <div className="row">
        <button className="primary" onClick={()=>go('edit')}>{resume?t('Lanjutkan draf','Continue draft'):t('Tulis naskah','Write a script')} →</button>
        <button onClick={()=>go('voices')}>＋ {t('Tambah suara','Add voice')}</button>
      </div>
    </div>
    <div className="overview">
      <VoicePreview t={t} voices={lib.voices.filter(v=>!v.archived)} open={()=>go('voices')}/>
      <div className="recent">
        {groups.map(({page,title,items,icon})=><div className="activity" key={page}>
          <div className="row">
            <h2>{title}</h2><small>{items.length}</small>
            <button className="all" aria-label={t('Buka ','Open ')+title} onClick={()=>go(page)}>{t('Lihat semua','View all')} ↗</button>
          </div>
          {!items.length&&<p>{t('Belum ada aktivitas.','No activity yet.')}</p>}
          {items.slice(0,2).map(item=><button className="entry" key={item.id} onClick={()=>visit(item)} title={item.title}>
            <svg aria-hidden="true" width="34" height="34" viewBox="0 0 24 24" stroke="currentColor" fill="none" strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round">
              <path d={icon}/>
            </svg>
            <span>{item.title}</span><small>{!('kind' in item)?'v'+item.revision:date.format(new Date(item.created))}</small>
            <span aria-hidden="true">{page==='jobs'?'▶':'↗'}</span></button>)}
        </div>)}
      </div>
    </div>
  </>
}
