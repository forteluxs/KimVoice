import {References} from './CloneStudio'
import {useState} from 'react'
import {api,media} from './api'
import type {Translate,Voice} from './model'

type Props={voices:Voice[],t:Translate,apply:(key:string)=>void,refresh:()=>Promise<void>}

export function Profiles({voices,t,apply,refresh}:Props){
  const [query,search]=useState('')
  const [filter,setFilter]=useState('all')
  const [category,setCategory]=useState('')
  const [edit,setEdit]=useState<Voice>()
  const [busy,setBusy]=useState(false)
  const categories=Array.from(new Set(voices.map(v=>v.category).filter((c):c is string=>!!c))).sort()
  const visible=voices.filter(v=>Boolean(v.archived)===(filter==='archive')&&
    (filter!=='favorites'||v.favorite)&&(!category||v.category===category)&&
    [v.name,v.category,v.notes,v.design].join(' ').toLowerCase().includes(query.trim().toLowerCase()))
    .sort((a,b)=>Number(!!b.favorite)-Number(!!a.favorite))
  async function update(v:Voice){
    setBusy(true)
    try{
      const {name,notes,category,favorite,archived}=v
      await api('voices/'+v.id+'?revision='+v.revision,{name,notes,category,favorite,archived},'PUT')
      await refresh()
      setEdit(undefined)
      if(category!==undefined&&!voices.some(item=>item.category===category))setCategory('')
    }finally{setBusy(false)}
  }
  return <>
    <div className="row spread"><h2>{t('Profil suara','Voice library')} · {visible.length}</h2>
      <input className="search" placeholder={t('Cari suara atau catatan…','Search voices or notes…')} type="search"
        value={query} onChange={e=>search(e.target.value)}/></div>
    <div className="row filters">
      {[['all',t('Semua','All')],['favorites',t('Favorit','Favorites')],['archive',t('Arsip','Archive')]].map(([id,label])=>
        <button key={id} className={id===filter?'active':''} aria-pressed={id===filter} onClick={()=>setFilter(id)}>{label}</button>)}
      <select aria-label={t('Kategori','Category')} value={category} onChange={e=>setCategory(e.target.value)}>
        <option value="">{t('Semua kategori','All categories')}</option>
        {categories.map(c=><option key={c}>{c}</option>)}</select>
    </div>
    {!visible.length&&<p>{voices.length?t('Tidak ada suara yang cocok.','No matching voices.'):t('Unggah rekaman atau desain suara pertama lo.','Upload a recording or design your first voice.')}</p>}
    {visible.map(v=><article key={v.id}>
      <div className="row"><b className="avatar">{v.name[0].toUpperCase()}</b>
        <div className="grow"><h3>{v.name}</h3><small>{v.category||v.design||(v.adapter?'LoRA':t('Referensi','Reference'))}</small></div>
        <button disabled={busy||!!edit} aria-label={t('Favorit','Favorite')+' '+v.name} aria-pressed={!!v.favorite}
          className={v.favorite?'starred':''} onClick={()=>update({...v,favorite:!v.favorite})}>{v.favorite?'★':'☆'}</button>
        {!v.archived&&<button onClick={()=>apply(v.id)}>{t('Pakai di naskah','Apply to script')} →</button>}
      </div>
      {v.references&&<References refs={v.references} t={t}/>}
      {v.notes&&<p>{v.notes}</p>}
      <audio controls preload="none" src={media(v.id)}/>
      <details><summary>{t('Transkrip','Transcript')}</summary>{v.transcript}</details>
      {edit?.id===v.id?<form className="metadata" onSubmit={e=>{e.preventDefault();void update(edit)}}>
        <label>{t('Nama','Name')}<input required maxLength={150} value={edit.name} onChange={e=>setEdit({...edit,name:e.target.value})}/></label>
        <label>{t('Kategori','Category')}<input maxLength={50} list="categories" value={edit.category||''} onChange={e=>setEdit({...edit,category:e.target.value})}/></label>
        <datalist id="categories">{categories.map(c=><option key={c}>{c}</option>)}</datalist>
        <label>{t('Catatan','Notes')}<textarea maxLength={500} value={edit.notes||''} onChange={e=>setEdit({...edit,notes:e.target.value})}/></label>
        <div className="row"><button className="primary" disabled={busy||!edit.name.trim()}>{t('Simpan','Save')}</button>
          <button type="button" onClick={()=>setEdit(undefined)}>{t('Batal','Cancel')}</button></div>
      </form>:<div className="row tools">
        <button disabled={busy||!!edit} onClick={()=>setEdit(v)}>{t('Edit profil','Edit profile')}</button>
        <button disabled={busy||!!edit} onClick={()=>update({...v,archived:!v.archived})}>
          {v.archived?t('Pulihkan','Restore'):t('Arsipkan','Archive')}</button>
      </div>}
    </article>)}
  </>
}
