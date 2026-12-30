import {useEffect,useState} from 'react'
import type {Translate} from '../model'
import {catalogue,decode,read,wav} from './audio'
import {custom} from './custom'
import type {Sound} from './plan'
import './library.css'

const key='kimvoice.effects.stars'
export function useLibrary(){
  const [kit,setKit]=useState<Sound[]>([]),[local,setLocal]=useState<Sound[]>([])
  const [missing,fail]=useState(false),[blocked,block]=useState(false)
  useEffect(()=>{
    catalogue().then(setKit).catch(()=>fail(true))
    custom().then(setLocal).catch(()=>block(true))
  },[])
  return {kit,local,setLocal,missing,blocked}
}
type Props={lib:ReturnType<typeof useLibrary>,t:Translate,action:string,apply:(sound:Sound)=>Promise<void>,disabled?:boolean}
export function Library({lib,t,action,apply,disabled}:Props){
  const {kit,local,missing,blocked,setLocal}=lib
  const [stars,favorite]=useState<string[]>(()=>{try{
    const ids=JSON.parse(localStorage.getItem(key)||'[]')
    if(Array.isArray(ids))return ids
  }catch{}return []})
  const [query,search]=useState(''),[group,filter]=useState(''),[id,select]=useState('')
  const [busy,wait]=useState(false),[error,warn]=useState('')
  const [file,setFile]=useState<File>(),[tags,tag]=useState(''),[sync,setSync]=useState(0)
  const sounds=[...local,...kit]
  const rows=sounds.filter(s=>(!group||(group==='*'?stars.includes(s.id):s.group===group))&&
    [s.id,s.name,s.group,...s.tags].join(' ').toLowerCase().includes(query.trim().toLowerCase()))
  const picked=rows.find(s=>s.id===id)??rows[0]
  const [preview,play]=useState<{id:string,url:string}>()
  useEffect(()=>{
    play(undefined)
    if(!picked)return
    let live=true,url=''
    read(picked).then(audio=>{
      if(live){url=URL.createObjectURL(wav(audio));play({id:picked.id,url})}
    }).catch(()=>{if(live)warn(t('Gagal membuka efek. Coba efek lain.','Cannot open clip. Try another effect.'))})
    return ()=>{live=false;if(url)URL.revokeObjectURL(url)}
  },[picked])
  async function run(fn:()=>Promise<void>){
    wait(true);warn('')
    try{await fn()}catch(e){warn(e instanceof Error&&e.message.startsWith('SFX ·')?e.message:
      t('Periksa berkas, titik sinkron, server dan ruang penyimpanan.','Check file, sync point, server and storage.'))}finally{wait(false)}
  }
  async function save(){
    if(!file||file.size>5*1024**2)throw Error()
    const audio=await decode(file)
    if(!Number.isInteger(sync)||!(sync>=0&&sync<audio.duration*1000))throw Error()
    const sound={id:crypto.randomUUID(),name:file.name.slice(0,100),group:'custom',
      duration:audio.duration,sync:sync/1000,duck:-4,tags:tags.split(','),blob:wav(audio)}
    setLocal(await custom(sound));filter('custom');search('');select(sound.id);setFile(undefined);tag('');setSync(0)
  }
  return <div className="fxLib">
    {missing&&<small role="alert">{t('Pasang pustaka lalu build ulang','Install kit and rebuild')} · python3 setup-sfx.py</small>}
    <input type="search" aria-label={t('Cari efek','Search effects')} placeholder={t('Cari efek · pop, money…','Search · pop, money…')} value={query} onChange={e=>search(e.target.value)}/>
    <select aria-label={t('Kategori','Category')} value={group} onChange={e=>filter(e.target.value)}>
      <option value="">{t('Semua','All')} · {sounds.length}</option><option value="*">★ {t('Favorit','Favorites')}</option>
      {[...new Set(sounds.map(s=>s.group))].map(g=><option key={g} value={g}>{g}</option>)}
    </select>
    {picked?<><select aria-label="SFX" value={picked.id} onChange={e=>select(e.target.value)}>
      {rows.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select>
      <small>{rows.length} · {picked.duration.toFixed(3)} s · Sync {Math.round(picked.sync*1000)} ms · VO {picked.duck} dB</small>
      <audio controls src={preview?.id===picked.id?preview.url:undefined}/>
      <div className="row">
        <button aria-label={t('Favorit','Favorite')} aria-pressed={stars.includes(picked.id)} onClick={()=>run(async()=>{
          const next=stars.includes(picked.id)?stars.filter(x=>x!==picked.id):[...stars,picked.id]
          localStorage.setItem(key,JSON.stringify(next));favorite(next)
        })}>{stars.includes(picked.id)?'★':'☆'}</button>
        <button disabled={busy||disabled} onClick={()=>run(()=>apply(picked))}>＋ {action}</button>
        {picked.blob&&<button disabled={busy} onClick={()=>run(async()=>{
          if(confirm(t('Hapus efek lokal ini?','Delete this local effect?')))setLocal(await custom(undefined,picked.id))
        })}>{t('Hapus','Delete')}</button>}
      </div></>:<small>{t('Tidak ada efek','No effects')}</small>}
    {blocked?<small>{t('Aktifkan IndexedDB untuk impor','Enable IndexedDB for imports')}</small>:<details>
      <summary>{t('Impor efek lokal','Import local SFX')} · 10 s / 5 MiB</summary>
      <input type="file" accept="audio/*" onChange={e=>{setFile(e.target.files?.[0]);e.target.value=''}}/>
      {file&&<small>{file.name}</small>}
      <label>Tags<input maxLength={160} value={tags} onChange={e=>tag(e.target.value)}/></label>
      <label>Sync (ms)<input type="number" min={0} max={9999} value={sync} onChange={e=>setSync(+e.target.value)}/></label>
      <button disabled={!file||busy} onClick={()=>run(save)}>{t('Simpan di browser','Save in browser')}</button>
    </details>}
    {error&&<small role="alert">{error}</small>}
  </div>
}
