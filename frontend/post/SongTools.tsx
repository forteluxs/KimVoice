import {useState} from 'react'
import type {Translate} from '../model'
import type {Settings} from './music'
import {draft,genres,savePreset,sections,type Preset} from './song'

const key='kimvoice.presets.v1'
function read():[string,Preset][]{
  try{
    const rows=JSON.parse(localStorage.getItem(key)||'[]')
    if(Array.isArray(rows))return rows.filter(row=>Array.isArray(row)&&typeof row[0]==='string'&&typeof row[1]?.style==='string')
  }catch{/* Storage may be disabled. Saving surfaces an error. */}
  return []
}
export function SongTools({s,seconds,patch,t}:{s:Settings,seconds:number,patch:(v:Partial<Settings>)=>void,t:Translate}){
  const [custom,set]=useState(read)
  const [error,warn]=useState(false)
  const [name,rename]=useState(''),[theme,write]=useState('')
  const topic=theme.trim()||(s.mode==='jingle'?s.brand:'')
  const candidate=draft(topic,s.language,seconds)
  const [previous,remember]=useState<string>()
  function store(rows:[string,Preset][]){
    try{localStorage.setItem(key,JSON.stringify(rows));set(rows);warn(false)}
    catch{warn(true)}
  }
  function replace(lyrics:string){remember(s.lyrics);patch({lyrics})}
  const vocal=s.mode!=='instrumental'
  return <details className="songTools">
    <summary>{vocal?t('Penulis lagu · Draf, struktur & preset','Songwriter · Draft, sections & presets'):t('Preset genre','Genre presets')}</summary>
    <div className="musicGrid">
      <div>
        <div className="row">{Object.entries(genres).map(([k,v])=><button key={k} onClick={()=>patch(v)}>{k}</button>)}</div>
        {vocal&&<label>{t('Arahan vokal','Vocal direction')}
          <input maxLength={180} value={s.direction||''} onChange={e=>patch({direction:e.target.value})} placeholder={t('Lembut di bait, bertenaga di reff','Soft verses, powerful chorus')}/></label>}
        <div className="row">
          <input className="grow" value={name} maxLength={40} placeholder={t('Nama preset','Preset name')} aria-label={t('Nama preset','Preset name')} onChange={e=>rename(e.target.value)}/>
          <button disabled={!name.trim()||!s.style.trim()||custom.length>=20&&!custom.some(([k])=>k===name.trim())}
            onClick={()=>store(savePreset(custom,name.trim(),s))}>{custom.some(([k])=>k===name.trim())?t('Perbarui','Update'):t('Simpan preset','Save preset')}</button>
        </div>
        <small>{t('Tersimpan di browser','Saved in this browser')} · {custom.length}/20</small>
        {custom.map(([k,v])=><div className="row" key={k}>
          <button onClick={()=>patch(v)}>{k}</button>
          <button aria-label={t('Hapus ','Delete ')+k} onClick={()=>store(custom.filter(([n])=>n!==k))}>×</button>
        </div>)}
        {error&&<p role="alert">{t('Gagal menyimpan preset','Could not save presets')}</p>}
      </div>
      {vocal&&<div>
        <label>{t('Tema atau judul','Theme or title')}
          <input value={theme} maxLength={80} placeholder={s.mode==='jingle'?s.brand:t('Judul lagu','Song title')} onChange={e=>write(e.target.value)}/></label>
        <small>{t('Templat lokal mengikuti bahasa lirik dan durasi','Local template using lyric language and duration')} · {seconds}s</small>
        {candidate&&<pre>{candidate}</pre>}
        <div className="row">
          <button disabled={!candidate||candidate===s.lyrics} onClick={()=>replace(candidate)}>{t('Ganti lirik dengan draf','Replace lyrics with draft')}</button>
          {previous!==undefined&&<button onClick={()=>{patch({lyrics:previous});remember(undefined)}}>{t('Pulihkan lirik','Restore lyrics')}</button>}
        </div>
        <div className="row">{sections.map(section=>{
          const next=(s.lyrics.trimEnd()+'\n\n['+section+']\n').trimStart()
          return <button key={section} disabled={next.length>1500} onClick={()=>replace(next)}>＋ {section}</button>
        })}</div>
      </div>}
    </div>
  </details>
}
