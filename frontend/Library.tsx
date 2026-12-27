import {useState,useEffect} from 'react'
import {Training,AdapterCard} from './Training'
import {CloneImport} from './CloneStudio'
import {Profiles} from './Profiles'
import {api} from './api'
import type {Library,Translate} from './model'

type Props={refresh:()=>Promise<void>,library:Library,t:Translate,submit:(request:Promise<string>)=>void,useVoice:(voice:string)=>void}
export function Voices({refresh,library,t,submit,useVoice}:Props){
  const [mode,setMode]=useState('clone')
  const [sample,setSample]=useState('')
  useEffect(()=>()=>{if(sample)URL.revokeObjectURL(sample)},[sample])
  const [name,setName]=useState('')
  const [start,setStart]=useState(0)
  const [duration,setDuration]=useState(10)
  const [text,setText]=useState('')
  const labels:Record<string,string>={
    'female':'Perempuan','male':'Laki-laki','young adult':'Dewasa muda','middle-aged':'Paruh baya',
    'elderly':'Lansia','moderate pitch':'Sedang','low pitch':'Rendah','high pitch':'Tinggi'
  }
  const modes={clone:t('Kloning','Clone'),long:t('Multi-referensi','Multi-reference'),design:t('Desain','Design'),training:'LoRA'}
  return <div className="workspace">
    <section>
      <Profiles voices={library.voices} t={t} apply={useVoice} refresh={refresh}/>
      {library.adapters.map(a=><AdapterCard adapter={a} key={a.id} t={t} submit={submit} library={library}/>)}
    </section>
    <aside className="panel">
      <div className="row">{Object.entries(modes).map(([key,label])=><button type="button" className={key===mode?'active':''} key={key} onClick={()=>{if(mode!==key){setSample('');setMode(key)}}}>{label}</button>)}</div>
      {mode==='long'?<CloneImport t={t} submit={submit}/>:<>
      <label>{t('Nama profil','Profile name')}<input name="name" required maxLength={150} value={name} onChange={e=>setName(e.target.value)}/></label>
      {mode==='training'?<Training name={name} voices={library.voices} t={t} submit={submit}/>:<form onSubmit={e=>{
        e.preventDefault()
        const data=new FormData(e.currentTarget)
        data.set('name',name)
        if(mode==='clone')submit(api('reference',data))
        if(mode==='design')submit(api('design',{name,design:data.getAll('attr').filter(Boolean).join(', ')}))
      }}>
      {mode==='clone'&&<>
        <label>{t('Audio referensi · maks. 64 MiB','Reference audio · max 64 MiB')}<input type="file" name="file" required accept="audio/*,.aac,.m4a,.mp4" onChange={e=>{
          const file=e.target.files?.[0];setSample(file?URL.createObjectURL(file):'')
        }}/></label>
        {sample&&<audio controls src={sample} onPlay={e=>{e.currentTarget.currentTime=start}}
          onTimeUpdate={e=>{if(e.currentTarget.currentTime>=start+duration)e.currentTarget.pause()}}/>}
        <div className="pair"><label>{t('Mulai (detik)','Start (s)')}<input type="number" name="start" step=".1" min="0" max="3600" value={start} onChange={e=>setStart(+e.target.value)}/></label>
          <label>{t('Durasi (detik)','Length (s)')}<input type="number" name="duration" min="1" max="20" step=".1" value={duration} onChange={e=>setDuration(+e.target.value)}/></label></div>
        <label>{t('Transkrip potongan','Clip transcript')}<textarea rows={4} name="transcript" value={text} onChange={e=>setText(e.target.value)}
          placeholder={t('Kosongkan untuk Whisper lokal','Leave blank for local Whisper')}/></label>
      </>}
      {mode==='design'&&<>
        {[[t('Suara','Voice'),'female','male'],[t('Usia','Age'),'young adult','middle-aged','elderly'],
          [t('Nada','Pitch'),'moderate pitch','low pitch','high pitch']].map(([label,...values])=>
          <label key={label}>{label}<select name="attr">{values.map(v=><option key={v} value={v}>{t(labels[v],v)}</option>)}</select></label>)}
      </>}
      <p>{t('Gunakan rekaman yang lo punya izin pakai.','Use recordings you have permission to use.')}</p>
      <button className="primary" disabled={!name.trim()}>{t('Buat profil','Create profile')}</button>
      </form>}</>}
    </aside>
  </div>
}
