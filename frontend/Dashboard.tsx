import {motion} from 'motion/react'
import type {Job,Library,ProjectRef,Translate} from './model'

type Props={
  lib:Library, jobs:Job[], t:Translate, go:(page:string)=>void,
  load:(item:ProjectRef)=>void, listen:(id:string)=>void, resume:boolean
}

export function Dashboard({lib,jobs,t,go,load,listen,resume}:Props){
  const audio=jobs.filter(j=>j.kind==='render'&&j.state==='done')
  const date=new Intl.DateTimeFormat(t('id-ID','en-GB'),{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})
  const cards=[
    ['projects',t('Proyek','Projects'),lib.projects.length],
    ['voices',t('Profil suara','Voice profiles'),lib.voices.length],
    ['jobs',t('Hasil audio','Audio renders'),audio.length]
  ] as const
  return <>
    <section className="hero">
      <div className="heroText">
        <small>OMNIVOICE &nbsp; / &nbsp; {lib.rate/1000} kHz</small>
        <h1>{t('Studio suara','Voice studio')}</h1>
        <div className="row">
          <button className="primary" onClick={()=>go('edit')}>{resume?t('Lanjutkan draf','Continue draft'):t('Tulis naskah','Write a script')} →</button>
          <button onClick={()=>go('voices')}>＋ {t('Tambah suara','Add voice')}</button>
        </div>
      </div>
      <svg viewBox="0 0 440 180" aria-hidden="true" className="signal">
        <defs><linearGradient id="accent"><stop stopColor="#65d9ba"/><stop offset="1" stopColor="#d6f8af"/></linearGradient></defs>
        <g fill="url(#accent)">{Array.from({length:74},(_,i)=>{
          const h=5+Math.pow(Math.sin(i*.095),2)*(38+110*Math.abs(Math.sin(i*.42)))
          return <motion.rect key={i} x={6*i} width={3.6} y={90-h/2} height={h} rx={2}
            initial={{scaleY:.12}} animate={{scaleY:1}} transition={{delay:i*.007,duration:.45}}/>
        })}</g>
      </svg>
    </section>
    <div className="totals">{cards.map(([page,name,count])=>
      <button key={page} onClick={()=>go(page)}><b>{count}</b><span>{name}</span><span aria-hidden="true">↗</span></button>)}</div>
    <div className="recents">
      <section><h2>{t('Buka proyek','Open a project')}</h2>
        {!lib.projects.length&&<p>{t('Proyek yang lo simpan akan muncul di sini.','Saved projects will appear here.')}</p>}
        {lib.projects.slice(0,5).map(item=><button key={item.id} onClick={()=>load(item)}>
          <span>{item.title}</span><small>v{item.revision}</small> →</button>)}</section>
      <section><h2>{t('Audio terbaru','Recent audio')}</h2>
        {!audio.length&&<p>{t('Buat audio dari editor untuk mendengarnya di sini.','Generate audio in the editor to listen here.')}</p>}
        {audio.slice(0,5).map(j=><button key={j.id} onClick={()=>listen(j.id)}>
          <b className="avatar">▶</b><span>{j.title}</span><small>{date.format(new Date(j.created))}</small></button>)}</section>
    </div>
  </>
}
