import {QuickSpeech,type QuickProps} from './QuickSpeech'
import type {Job,Library,ProjectRef,Translate} from './model'

type Props=QuickProps & {
  lib:Library, jobs:Job[], t:Translate, go:(page:string)=>void,
  load:(item:ProjectRef)=>void, listen:(id:string)=>void, resume:boolean,openTool:(id:string)=>void
}

export function Dashboard({lib,jobs,t,go,load,listen,resume,openTool,...quick}:Props){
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
  return <div className="homeStudio">
    <div className="welcome">
      <h1>{t('Studio','Voice')} <em>{t('suara','studio')}</em></h1>
      <div>
        <p>{t('Pilih suara dan tulis naskah. Buat narasi langsung di perangkatmu.','Choose a voice and write your script. Generate speech on your device.')}</p>
        <button onClick={()=>go('edit')}>{resume?t('Lanjutkan draf','Continue draft'):t('Buka editor lengkap','Open full editor')} →</button>
      </div>
    </div>
    <QuickSpeech {...quick} t={t} go={go} voices={lib.voices.filter(v=>!v.archived)}/>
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
}
