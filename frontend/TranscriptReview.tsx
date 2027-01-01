import {useEffect,useRef,useState} from 'react'
import {VoiceQuestion} from './VoiceQuestion'
import {api,root,media} from './api'
import type {Cue} from './Captions'
import type {Job,Translate} from './model'

import {Kajian} from './Kajian'
import type {TimedLine as Line,Hit} from './kajian'
type Edition={verses?:Hit[],revision:number,source:string,cues:Line[],summary:Cue[],chapters:Cue[],highlights:Cue[]}
type Output={sources?:Cue[],question?:string,voice?:string,text?:string,translations?:string[],labels?:number[]}
type Props={id:string,t:Translate,jobs:Job[],states:Record<string,string>}
type Edits=Record<number,Line>
const drafts=new Map<string,Edits>()

function time(ms:number){
  const seconds=Math.floor(ms/1000)
  return [Math.floor(seconds/3600),Math.floor(seconds%3600/60),seconds%60].map(v=>String(v).padStart(2,'0')).join(':')
}

export function Highlights({t,items,seek,title}:{t:Translate,items:Cue[],seek:(c:Cue,end?:number)=>void,title?:string}){
  return <div className="highlights">
    <h3>{title||t('Ringkasan otomatis','Automatic summary')}</h3>
    <small>{t('Klik waktu untuk mendengarkan cuplikan.','Select a time to play the passage.')}</small>
    {items.map((cue,i)=><div className="passage" key={i}>
      <button onClick={()=>seek(cue,cue.end)}>{time(cue.start)} – {time(cue.end)}</button><span>{cue.text}</span>
    </div>)}
  </div>
}

export function Reader({id,t,jobs,states}:Props){
  const [doc,show]=useState<Edition>()
  const [error,fail]=useState('')
  const [query,search]=useState('')
  const [page,turn]=useState(0)
  const [view,tab]=useState<'summary'|'chapters'|'highlights'>('summary')
  const [edits,setEdits]=useState<Edits>({})
  const [editing,edit]=useState(false)
  const [busy,lock]=useState(false)
  const [action,choose]=useState('summary')
  const [language,lang]=useState('id')
  const [question,ask]=useState('')
  const [recording,pick]=useState<File>()
  const [speak,voice]=useState(false)
  const [speakers,count]=useState(0)
  const [selected,select]=useState('')
  const [output,result]=useState<Output>()
  const player=useRef<HTMLAudioElement>(null)
  const stop=useRef<number|undefined>(undefined)
  const route='reviews/'+id
  const history=jobs.filter(j=>j.parent===id&&j.edition===doc?.revision)
  const job=history.find(j=>j.id===selected)
  const key=id+'-'+doc?.revision
  const dirty=Object.keys(edits).length>0
  const actions:Record<string,string>={
    chat:t('Tanya audio','Ask audio'),describe:t('Deskripsi audio','Audio description'),
    summary:t('Ringkasan AI','AI summary'),speakers:t('Pisahkan pembicara','Detect speakers'),
    translate:t('Terjemahkan','Translate'),article:t('Artikel','Article'),caption:t('Caption sosial','Social caption'),
    voiceover:t('Naskah VO','Voiceover script')
  }
  useEffect(()=>{
    let live=true
    api<Edition>(route).then(x=>{
      if(!live)return
      show(x)
      const saved=drafts.get(id+'-'+x.revision)
      if(saved){setEdits(saved);edit(true)}
    }).catch(e=>{if(live)fail(String(e))})
    return ()=>{live=false}
  },[route])
  useEffect(()=>{
    let live=true
    result(undefined)
    if(job?.state==='done')api<{result:Output}>('jobs/'+job.id).then(x=>{if(live)result(x.result)})
      .catch(e=>{if(live)fail(String(e))})
    return ()=>{live=false}
  },[job?.id,job?.state])
  useEffect(()=>{
    if(!dirty)return
    function warn(e:BeforeUnloadEvent){e.preventDefault();e.returnValue=true}
    window.addEventListener('beforeunload',warn)
    return ()=>window.removeEventListener('beforeunload',warn)
  },[dirty])
  useEffect(()=>{
    if(!doc?.verses)return
    // Native timeupdate can be slower than a single word.
    const audio=player.current
    let frame=0
    function check(){
      if(!audio||audio.paused||stop.current===undefined)return
      if(audio.currentTime*1000>=stop.current){
        audio.pause();stop.current=undefined
      }else frame=requestAnimationFrame(check)
    }
    function schedule(){cancelAnimationFrame(frame);frame=requestAnimationFrame(check)}
    audio?.addEventListener('playing',schedule)
    audio?.addEventListener('seeked',schedule)
    return ()=>{
      cancelAnimationFrame(frame)
      audio?.removeEventListener('playing',schedule)
      audio?.removeEventListener('seeked',schedule)
    }
  },[doc])
  function seek(c:Cue,end?:number){
    const audio=player.current
    if(!audio)return
    stop.current=end
    audio.currentTime=c.start/1000
    void audio.play().catch(()=>fail(t('Periksa audio sumber.','Check the source audio.')))
  }
  function update(next:Edits){
    setEdits(next)
    if(Object.keys(next).length)drafts.set(key,next)
    else drafts.delete(key)
  }
  async function run(operation:()=>Promise<void>){
    fail('');lock(true)
    try{await operation()}catch(e){fail(String(e))}finally{lock(false)}
  }
  if(!doc)return <p role="status">{error||'…'}</p>
  const {cues,revision}=doc
  const rows=cues.map((c,i)=>({c,i})).filter(({c})=>!query||[c.text,c.speaker].join(' ').toLowerCase().includes(query.toLowerCase()))
  const size=60
  const views={summary:t('Ringkasan','Summary'),chapters:t('Bab otomatis','Chapters'),highlights:t('Sorotan','Highlights')}
  const save=()=>run(async()=>{
    const lines=cues.map((c,i)=>{const row=edits[i]||c;return {text:row.text,speaker:row.speaker||'',timing:row.timing}})
    await api(route,{revision,lines},'PUT')
    const fresh=await api<Edition>(route)
    update({});show(fresh);edit(false);select('');turn(0);search('')
  })
  return <>
    <audio controls ref={player} src={media(doc.source)} preload="metadata" onTimeUpdate={e=>{
      if(stop.current!==undefined&&e.currentTarget.currentTime*1000>=stop.current){
        e.currentTarget.pause();stop.current=undefined
      }
    }}/>
    {error&&<p role="alert">{error}</p>}
    {doc.verses&&<>
      <Kajian id={id} t={t} lines={cues.map((c,i)=>edits[i]||c)} hits={doc.verses} seek={seek}
        change={patch=>{update({...edits,...patch});edit(true)}} busy={busy}/>
      {dirty&&<div className="row"><button disabled={busy} className="primary" onClick={save}>{t('Simpan','Save')}</button>
        <button disabled={busy} onClick={()=>{update({});edit(false)}}>{t('Batal edit','Discard edits')}</button></div>}
    </>}
    <div className="row">{Object.entries(views).map(([name,label])=>
      <button key={name} aria-pressed={name===view} className={name===view?'active':''} onClick={()=>tab(name as keyof typeof views)}>{label}</button>)}</div>
    <Highlights t={t} items={doc[view]} seek={seek} title={views[view]}/>
    <div className="reviewTools">
      <h3>{t('Analisis lokal','Local analysis')} · v{revision}</h3>
      <div className="row">
        <label className="grow">{t('Tugas','Task')}<select value={action} onChange={e=>choose(e.target.value)}>
          {Object.entries(actions).map(([name,label])=><option key={name} value={name}>{label}</option>)}
        </select></label>
        {action==='speakers'?<label>{t('Pembicara','Speakers')}<select value={speakers} onChange={e=>count(Number(e.target.value))}>
          {Array.from({length:Math.min(12,cues.length)+1},(_,i)=><option value={i} key={i}>{i||'Auto'}</option>)}</select></label>:
          <label>{t('Bahasa hasil','Output language')}<select value={language} onChange={e=>lang(e.target.value)}>
            <option value="id">Indonesia</option><option value="en">English</option></select></label>}
        {action==='chat'&&<div className="audioQuestion">
          <label>{t('Pertanyaan','Question')}<textarea rows={2} maxLength={500} disabled={!!recording} value={question}
            onChange={e=>ask(e.target.value)} placeholder={t('Apa inti pembahasan ini?','What is the main point?')}/></label>
          <VoiceQuestion t={t} audio={recording} pick={pick}/>
          {output?.question&&<small>{t('Melanjutkan pertanyaan terpilih','Following up on the selected question')} · {output.question}</small>}
        </div>}
        {['chat','describe'].includes(action)&&<label className="check"><input type="checkbox" checked={speak} onChange={e=>voice(e.target.checked)}/>{t('Bacakan jawaban · OmniVoice','Read answer aloud · OmniVoice')}</label>}
        <button disabled={busy||dirty||(action==='chat'&&!question.trim()&&!recording)} className="primary" onClick={()=>run(async()=>{
          let source:string|undefined
          if(action==='chat'&&recording){
            const body=new FormData()
            body.set('file',recording)
            source=(await api<{id:string}>('assets',body)).id
          }
          const chat=action==='chat'?{question:source?'':question,recording:source,previous:output?.question?job?.id:undefined}:{}
          select(await api<string>(route+'/analysis',{revision,action,language,speakers,...chat,speak:speak&&['chat','describe'].includes(action)}))
          ask('');pick(undefined)
        })}>{t('Jalankan','Run')}</button>
      </div>
      <small>{action==='speakers'?t('Satu pembicara per segmen. Periksa percakapan yang tumpang tindih.','One speaker per segment. Review overlapping speech.'):
        t('Qwen3 · Periksa fakta dan nama sebelum menerbitkan. Terjemahan panjang bisa memakan waktu.','Qwen3 · Verify facts and names before publishing. Long translations can take time.')}</small>
      {!!history.length&&<label>{t('Hasil versi ini','Results for this version')}<select value={selected} onChange={e=>select(e.target.value)}>
        <option value="">{t('Tanpa analisis','No analysis')}</option>
        {history.map(j=><option key={j.id} value={j.id}>{actions[j.action||'']||j.title} · {j.action==='speakers'?'WeSpeaker':j.language?.toUpperCase()} · {states[j.state]} · {j.id.slice(0,5)}</option>)}
      </select></label>}
      {job&&['running','queued','stopping'].includes(job.state)&&<div className="row">
        <progress value={job.progress} max={job.total||1}/>{job.progress}/{job.total}
        <button disabled={job.state==='stopping'} onClick={()=>run(()=>api('cancel/'+job.id,{}))}>{t('Batalkan','Cancel')}</button></div>}
      {job?.error&&<p role="alert">{job.error}</p>}
      {output?.question&&<strong>{output.question}</strong>}
      {output?.voice&&<audio controls src={media(output.voice)}/>}
      {!!output?.sources?.length&&<details><summary>{t('Dengarkan sumber','Listen to evidence')}</summary>
        <Highlights title={t('Cuplikan','Passages')} t={t} items={output.sources} seek={seek}/></details>}
      {output?.text&&<><div className="reviewText">{output.text}</div>
        <button onClick={()=>run(()=>navigator.clipboard.writeText(output.text!))}>{t('Salin hasil','Copy result')}</button></>}
      {output?.translations&&<strong>{t('Terjemahan ada di bawah tiap segmen.','Translations appear under each segment.')}</strong>}
      {output?.labels&&<button disabled={dirty||busy} onClick={()=>{
        const next:Edits={}
        cues.forEach((c,i)=>{next[i]={...c,speaker:'S'+output.labels![i]}})
        update(next);edit(true);select('')
      }}>{t('Gunakan label di editor','Use labels in editor')}</button>}
    </div>
    <div className="row">{['txt','srt','vtt','summary','md','json','docx','pdf'].map(fmt=>
      <a key={fmt} download href={root+route+'/export/'+fmt+'?revision='+revision+(output&&job?.state==='done'?'&analysis='+job.id:'')}>
      ↓ {fmt==='summary'?t('Ringkasan TXT','Summary TXT'):fmt.toUpperCase()}</a>)}</div>
    {revision>0&&<a download href={root+'transcripts/'+id+'/txt'}>{t('Unduh transkrip asli','Download original transcript')} · TXT</a>}
    <small>{t('Ekspor memakai versi tersimpan dan hasil yang dipilih. TXT, SRT dan VTT mengikuti terjemahan jika dipilih.','Exports use the saved version and selected result. TXT, SRT and VTT use the translation when selected.')}</small>
    <div className="row"><h3 className="grow">{t('Transkrip','Transcript')} · {rows.length}</h3>
      <input className="search" type="search" placeholder={t('Cari kata…','Find words…')} value={query} onChange={e=>{turn(0);search(e.target.value)}}/>
      {editing?<><button disabled={busy} onClick={()=>{update({});edit(false)}}>{t('Batal edit','Discard edits')}</button>
        <button disabled={busy||!dirty} className="primary" onClick={save}>{t('Simpan','Save')}</button></>:
        <button onClick={()=>edit(true)}>{t('Edit transkrip','Edit transcript')}</button>}</div>
    {dirty&&<small>{t('Belum disimpan. Analisis baru tersedia setelah menyimpan.','Unsaved edits. Save before running analysis.')}</small>}
    <div className="scrollText" key={page+query}>
      {rows.slice(page*size,(page+1)*size).map(({c,i})=>{
        const row=edits[i]||c
        const speaker=output?.labels?'S'+output.labels[i]:row.speaker
        return <div key={i} className="passage"><button onClick={()=>seek(c,c.end)}>{time(c.start)}</button>
          <div className="reviewLine">{editing?<><input aria-label={t('Pembicara','Speaker')+' '+(i+1)} placeholder={t('Pembicara','Speaker')}
            disabled={busy} maxLength={60} value={row.speaker||''} onChange={e=>update({...edits,[i]:{...row,speaker:e.target.value}})}/>
            <textarea aria-label={t('Segmen','Segment')+' '+(i+1)} disabled={busy} maxLength={2000} value={row.text}
              onChange={e=>update({...edits,[i]:{...row,text:e.target.value}})}/></>:
            <span>{speaker&&<b>{speaker} · </b>}{row.text}</span>}
            {output?.translations&&<em>{output.translations[i]}</em>}</div>
        </div>
      })}
    </div>
    {rows.length>size&&<div className="row">
      <button disabled={!page} onClick={()=>turn(page-1)}>← {t('Sebelumnya','Previous')}</button>
      {page+1} / {Math.ceil(rows.length/size)}
      <button disabled={(page+1)*size>=rows.length} onClick={()=>turn(page+1)}>{t('Berikutnya','Next')} →</button>
    </div>}
  </>
}
