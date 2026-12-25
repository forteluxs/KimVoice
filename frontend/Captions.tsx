import {useEffect,useState} from 'react'
import {api,root} from './api'
import type {Translate} from './model'

export type Cue={text:string,start:number,end:number}
export type Sheet={revision:number,cues:Cue[]}

export function Captions({id,duration,preview,t,setRevision,transcript}:{
  id:string,duration:number,preview:(x:Cue)=>void,t:Translate,setRevision:(revision:number)=>void,transcript?:Cue[]
}){
  const route='assets/'+id+'/captions'
  const draft='kimvoice.captions.'+id
  const [sheet,set]=useState<Sheet>()
  const [dirty,mark]=useState(false)
  const [message,note]=useState('')
  const [saving,lock]=useState(false)
  const [reload,reset]=useState(0)
  useEffect(()=>{
    let live=true
    setRevision(0)
    api<Sheet>(route).then(data=>{
      if(!live)return
      const raw=sessionStorage.getItem(draft)
      const pending:Sheet|undefined=raw?JSON.parse(raw):undefined
      set(pending??data);mark(!!pending)
      if(!pending)setRevision(data.revision)
    }).catch(e=>{if(live)note(String(e))})
    return ()=>{live=false}
  },[route,reload,setRevision])
  if(!sheet)return <p>{message||'…'}</p>
  const {cues,revision}=sheet
  const invalid=cues.some((x,i)=>!x.text.trim()||x.start<(i?cues[i-1].end:0)||x.end<=x.start||x.end>duration)
  function edit(next:Cue[]){
    const data={revision,cues:next}
    setRevision(0);mark(true);set(data);note('')
    try{sessionStorage.setItem(draft,JSON.stringify(data))}catch{note(t('Draf hanya di memori. Simpan sekarang.','Draft held in memory only. Save now.'))}
  }
  function patch(index:number,change:Partial<Cue>){
    edit(cues.map((x,i)=>index===i?{...x,...change}:x))
  }
  async function save(){
    lock(true);note('')
    try{
      const next=await api<Sheet>(route+'?revision='+revision,{cues},'PUT')
      sessionStorage.removeItem(draft)
      mark(false);setRevision(next.revision);set(next)
    }catch(e){note(String(e))}finally{lock(false)}
  }
  const start=cues.at(-1)?.end??0
  return <section className="captions">
    <div className="row spread"><h2>Subtitle Studio</h2>
      <small>{cues.length} · {dirty?t('Belum disimpan','Unsaved'):'r'+revision}</small></div>
    {transcript&&<button className="active" disabled={saving} onClick={()=>{
      if(!cues.length||confirm(t('Ganti isi editor dengan transkrip ini?','Replace editor contents with this transcript?')))edit(transcript)
    }}>{t('Gunakan transkrip','Use transcript')} · {transcript.length}</button>}
    {!cues.length&&<p>{t('Jalankan transkripsi atau tambahkan subtitle manual.','Transcribe or add a caption manually.')}</p>}
    <fieldset disabled={saving}>
      <div className="cueList">{cues.map((x,i)=><div className="cue" key={i}>
        <div className="row">
          <button onClick={()=>preview(x)}>▶ {i+1}</button>
          {(['start','end'] as const).map(k=><label key={k}>{k==='start'?t('Mulai','Start'):t('Akhir','End')} · ms
            <input type="number" min="0" max={duration} value={x[k]} onChange={e=>patch(i,{[k]:Math.round(+e.target.value)})}/></label>)}
          <button aria-label={t('Hapus baris ','Remove cue ')+(i+1)} onClick={()=>edit(cues.filter((_,n)=>n!==i))}>×</button>
        </div>
        <textarea rows={2} aria-label={'Subtitle '+(i+1)} maxLength={2000} value={x.text} onChange={e=>patch(i,{text:e.target.value})}/>
      </div>)}</div>
      <div className="row toolbar">
        <button disabled={start>=duration||cues.length>=2000} onClick={()=>edit([...cues,{start,end:Math.min(duration,start+2500),text:''}])}>＋ Subtitle</button>
        <button className="primary" disabled={!dirty||!cues.length||invalid} onClick={()=>void save()}>{t('Simpan subtitle','Save captions')}</button>
        {dirty&&<button onClick={()=>{
          if(confirm(t('Buang draf dan muat ulang?','Discard draft and reload?'))){sessionStorage.removeItem(draft);set(undefined);note('');reset(n=>n+1)}
        }}>{t('Muat ulang','Reload')}</button>}
        {!dirty&&revision>0&&['srt','vtt','txt'].map(fmt=><a key={fmt} href={root+route+'/'+fmt} download>↓ {fmt.toUpperCase()}</a>)}
      </div>
    </fieldset>
    {invalid&&<p role="alert">{t('Periksa teks dan waktu. Baris tidak boleh tumpang tindih.','Check text and timing. Cues must not overlap.')}</p>}
    {message&&<p role="alert">{message}</p>}
  </section>
}
