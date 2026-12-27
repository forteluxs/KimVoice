import {useEffect,useState} from 'react'
import {api} from './api'
import type {Project,Translate} from './model'

type Rules=Project['dictionary']
type Props={natural:boolean,language:string,values:Rules,save:(next:Rules)=>void,t:Translate}

export function Dictionary({natural,language,values,save,t}:Props){
  const [defaults,setDefaults]=useState<Rules>({})
  const [word,setWord]=useState('')
  const [say,setSay]=useState('')
  const [query,search]=useState('')
  useEffect(()=>{
    let live=true
    void api<Rules>('dictionary?language='+language+'&natural='+natural).then(rows=>{if(live)setDefaults(rows)})
    return ()=>{live=false}
  },[language,natural])
  const matches=(k:string)=>k.toLowerCase().includes(query.toLowerCase())
  const custom=(k:string)=>Object.keys(values).find(x=>x.toLowerCase()===k.toLowerCase())
  function store(){
    const next={...values}
    const key=word.trim()
    const old=custom(key)
    if(old)delete next[old]
    save({...next,[key]:say.trim()})
    setWord('');setSay('');search('')
  }
  return <details><summary>{t('Kamus pelafalan','Pronunciation')} · {Object.keys(values).length}</summary>
    <p>{t('Frasa terpanjang dipakai lebih dulu. Coba e, é, è, atau ê lalu dengarkan hasilnya. Subtitle tetap asli.',
      'Longest phrase first. Try e, é, è, or ê and listen. Subtitles keep the original spelling.')}</p>
    {language==='id'&&<small>{t('Narasi natural membantu membaca salam Arab dan istilah Inggris seperti AI. Untuk satu kalimat penuh, pilih bahasa di segmen.','Natural narration helps read Arabic greetings and English terms like AI. Set the segment language for a full sentence.')}</small>}
    <label>{t('Kata atau frasa','Word or phrase')}<input maxLength={150} placeholder="buah apel" dir="auto" value={word} onChange={e=>setWord(e.target.value)}/></label>
    <label>{t('Dibaca','Read as')}<input maxLength={150} placeholder="buah apél" dir="auto" value={say} onChange={e=>setSay(e.target.value)}/></label>
    <button disabled={!word.trim()||!say.trim()} onClick={store}>{custom(word.trim())?t('Perbarui','Update'):t('Simpan aturan','Save rule')}</button>
    <input type="search" placeholder={t('Cari kamus…','Search dictionary…')} value={query} onChange={e=>search(e.target.value)}/>
    <div className="rules">
    {[values,defaults].map((group,i)=> <div key={i}>
      <small>{i?t('Bawaan','Built in'):t('Proyek','Project')}</small>
      {Object.entries(group).filter(([k,v])=>(matches(k)||matches(v))&&(!i||!custom(k))).map(([k,v])=>
        <div key={k} className="row"><button className="grow" onClick={()=>{setWord(k);setSay(v.trim())}}>
          <bdi>{k}</bdi> → {v}</button>
          {!i&&<button aria-label={t('Hapus ','Remove ')+k} onClick={()=>{const next={...values};delete next[k];save(next)}}>×</button>}
        </div>)}
    </div>)}
    </div>
  </details>
}
