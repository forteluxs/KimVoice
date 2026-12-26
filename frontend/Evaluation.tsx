import {useEffect,useRef,useState} from 'react'
import {api,media,root} from './api'
import type {Job,Translate} from './model'

type Word={expected:string,heard:string,op:string,start:number|null,end:number|null}
type Result={emotion?:{label:string,score:number},performance?:{rtf:number,ttfa_ms:number,stalls_ms:number,chunks:number},target_ipa?:string,audio_ipa?:string,per?:number,source:string,model:string,alignment:Word[],display:string,risks:string[],expression:string,
  gaps:number[],rate:number,markers:{kind:string,start:number}[],wer:number,cer:number,mos:number|null,
  snr:number|null,similarity:number|null,artifacts:number,ending_st:number|null,range_st:number|null,
  tail_ms:number|null,missing:number,extra:number,substitutions:number,pitch:number|null,duration:number}
type Report={text:string,spoken:string,version:string,best:number,rows:Result[]}
type Asset={id:string,name:string,archived:boolean}
type Props={jobs:Job[],t:Translate,states:Record<string,string>,providers:string[]}
const fmt=(n:number|null|undefined,unit='')=>n==null?'—':n+unit

function Detail({row,t,best}:{row:Result,t:Translate,best:boolean}){
  const player=useRef<HTMLAudioElement>(null)
  function listen(start:number){
    if(player.current){
      player.current.currentTime=start/1000
      void player.current.play()
    }
  }
  const labels:Record<string,string>={
    neutral:t('Netral','Neutral'),angry:t('Marah','Angry'),happy:t('Senang','Happy'),
    sad:t('Sedih','Sad'),surprised:t('Terkejut','Surprised'),fearful:t('Takut','Fearful'),
    disgusted:t('Jijik','Disgusted'),other:t('Lainnya','Other'),
    missing_end:t('Kata akhir hilang','Missing last word'),abrupt_end:t('Akhir mendadak','Abrupt ending'),
    flat_question:t('Periksa nada tanya','Check question contour'),long_pause:t('Jeda panjang','Long pause'),
    animated:t('Dinamis','Animated'),steady:t('Stabil','Steady'),moderate:t('Sedang','Moderate'),unknown:'—'
  }
  return <article className="qualityDetail">
    <h3>{row.model} {best&&' · '+t('Pilihan otomatis','Auto pick')}</h3>
    <a href={media(row.source)} download={row.model+'.wav'}>↓ WAV</a>
    <audio ref={player} controls preload="metadata" src={media(row.source)}/>
    <div className="qualityWords">{row.alignment.map((w,i)=>
      <button key={i} className={w.op} disabled={w.start==null} onClick={()=>listen(w.start!)}
        title={w.start==null?'—':w.start+'–'+w.end+' ms'}>
        {w.op==='equal'?w.heard:<>{w.expected&&<del>{w.expected}</del>} {w.heard&&<ins>{w.heard}</ins>}</>}
      </button>)}</div>
    <small>{t('Hilang / tambahan / berubah','Missing / extra / replaced')} · {row.missing} / {row.extra} / {row.substitutions}</small>
    <p>{row.display}</p>
    {row.emotion&&<small>{t('Ekspresi vokal (estimasi)','Vocal expression (estimate)')} · emotion2vec+ · {labels[row.emotion.label]||row.emotion.label} ({row.emotion.score})</small>}
    {row.performance&&<small>TTFA · {row.performance.ttfa_ms} ms · RTF {row.performance.rtf} × · {row.performance.chunks} {t('segmen','chunks')} · {t('Jeda buffer','Buffer stalls')} {row.performance.stalls_ms} ms</small>}
    {row.target_ipa&&<details><summary>{t('Fonem eksperimental','Experimental phonemes')} · PER {fmt(row.per,'%')}</summary>
      <p>G2P · {row.target_ipa}</p><p>CTC · {row.audio_ipa||'—'}</p>
      <small>{t('Dengarkan untuk memeriksa bunyi E. Prediksi bisa keliru.','Listen to verify vowels. Predictions can be wrong.')}</small></details>}
    <p>{t('Durasi','Duration')} {row.duration} ms · F0 {fmt(row.pitch,' Hz')} · {t('Rentang','Range')} {fmt(row.range_st,' st')} · {labels[row.expression]}</p>
    <p>{t('Jeda internal','Internal pauses')} · {row.gaps.join(' / ')||'—'} ms</p>
    <strong>{row.risks.map(r=>labels[r]).join(' · ')}</strong>
    <div className="qualityWords">{row.markers.map((m,i)=><button key={i} onClick={()=>listen(Math.max(0,1000*m.start/row.rate-150))}>{m.kind} · {(m.start/row.rate).toFixed(2)} s</button>)}</div>
  </article>
}

function Comparison({data,t}:{data:Report,t:Translate}){
  return <>
    <small>{data.version} · {t('Naskah dan bacaan','Script and reading')}</small>
    <h3>{data.text}</h3><p>{data.spoken}</p>
    <div className="qualityTable"><table><thead><tr>
      {['Model','WER ↓','CER ↓','DNSMOS ↑','SNR ≈',t('Kemiripan','Similarity'),t('Artefak','Artifacts'),t('Nada akhir','End pitch'),t('Hening akhir','End silence')].map(s=><th key={s}>{s}</th>)}
    </tr></thead><tbody>{data.rows.map((r,i)=><tr key={i}>
      <th>{i===data.best?'★ ':''}{r.model}</th><td><meter min={0} max={100} value={Math.min(r.wer,100)}/>{fmt(r.wer,'%')}</td>
      <td>{fmt(r.cer,'%')}</td><td>{fmt(r.mos)}</td><td>{fmt(r.snr,' dB')}</td><td>{fmt(r.similarity)}</td>
      <td>{r.artifacts}</td><td>{fmt(r.ending_st,' st')}</td><td>{fmt(r.tail_ms,' ms')}</td>
    </tr>)}</tbody></table></div>
    <small>{t('DNSMOS dan SNR adalah estimasi. Klik kata untuk mendengarkan. Tanda — berarti data tidak tersedia.','DNSMOS and SNR are estimates. Click a word to listen. A dash means unavailable.')}</small>
    {data.rows.map((row,i)=><Detail key={i} row={row} t={t} best={i===data.best}/>)}
  </>
}

export function Evaluation({jobs,t,states,providers}:Props){
  const [cases,load]=useState<Record<string,string>>({})
  const [assets,list]=useState<Asset[]>([])
  const [text,script]=useState('')
  const [reference,ref]=useState('')
  const [inputs,change]=useState([{source:'',model:''}])
  const [selection,select]=useState('')
  const [report,show]=useState<Report>()
  const [error,fail]=useState('')
  const [busy,lock]=useState(false)
  const history=jobs.filter(j=>j.kind==='evaluation')
  const job=selection?history.find(j=>j.id===selection):history[0]
  useEffect(()=>{
    Promise.all([api<{cases:Record<string,string>}>('evaluation'),api<Asset[]>('assets')]).then(([d,a])=>{
      load(d.cases);list(a.filter(x=>!x.archived))
    }).catch(e=>fail(String(e)))
  },[])
  useEffect(()=>{
    let live=true
    show(undefined)
    if(job?.state==='done')api<{result:Report}>('jobs/'+job.id).then(x=>{if(live)show(x.result)}).catch(e=>{if(live)fail(String(e))})
    return ()=>{live=false}
  },[job?.id,job?.state])
  async function run(fn:()=>Promise<void>){
    lock(true);fail('')
    try{await fn()}catch(e){fail(String(e))}finally{lock(false)}
  }
  const options=assets.map(a=><option key={a.id} value={a.id}>{a.name}</option>)
  return <div className="lab quality">
    <header><small>KimVoice · EvalKit</small><h1>{t('Evaluasi suara','Voice evaluation')}</h1></header>
    <div className="labgrid"><aside className="panel">
      <label>{t('Contoh uji','Test case')}<select value={Object.keys(cases).find(k=>cases[k]===text)||''} onChange={e=>script(cases[e.target.value]||'')}>
        <option value="">{t('Naskah sendiri','Custom script')}</option>{Object.keys(cases).map(k=><option key={k} value={k}>{cases[k]}</option>)}</select></label>
      <label>{t('Naskah acuan','Expected script')}<textarea rows={3} maxLength={2000} value={text} onChange={e=>script(e.target.value)}/></label>
      <label>{t('Impor rekaman','Import recording')}<input type="file" disabled={busy} accept="audio/*,video/*" onChange={e=>{
        const file=e.target.files?.[0];if(!file)return
        const body=new FormData();body.set('file',file);e.target.value=''
        void run(async()=>{
          const asset=await api<Asset>('assets',body)
          list(a=>[asset,...a]);change(old=>{
            const n=old.findIndex(x=>!x.source)
            return n<0?old:old.map((x,i)=>i===n?{...x,source:asset.id}:x)
          })
        })
      }}/></label>
      <label>{t('Acuan pembicara','Speaker reference')}<select value={reference} onChange={e=>ref(e.target.value)}><option value="">—</option>{options}</select></label>
      {inputs.map((c,i)=><fieldset key={i}><legend>{t('Kandidat','Candidate')} {i+1}</legend>
        <select aria-label={t('Rekaman','Recording')+' '+(i+1)} value={c.source} onChange={e=>change(inputs.map((x,j)=>i===j?{...x,source:e.target.value}:x))}>
          <option value="">—</option>
          {providers.map(m=><option key={m} value={'tts:'+m}>{t('Buat baru','Generate')} · {m}</option>)}{options}</select>
        <input placeholder={t('Nama model atau take','Model or take name')} maxLength={150} value={c.model} onChange={e=>change(inputs.map((x,j)=>i===j?{...x,model:e.target.value}:x))}/>
        {inputs.length>1&&<button onClick={()=>change(inputs.filter((_,j)=>i!==j))}>{t('Keluarkan','Remove')}</button>}
      </fieldset>)}
      <small>{t('Pilih audio atau buat suara baru dengan profil bawaan. Acuan hanya untuk mengukur kemiripan.','Select a recording or generate with the default voice. The reference is only used to measure similarity.')}</small>
      <button disabled={inputs.length>=8} onClick={()=>change([...inputs,{source:'',model:''}])}>+ {t('Tambah kandidat','Add candidate')}</button>
      <button className="primary" disabled={busy||!text.trim()||inputs.some(c=>!c.source)} onClick={()=>run(async()=>{
        const candidates=inputs.map((x,i)=>x.source.startsWith('tts:')?
          {provider:x.source.slice(4),model:x.model.trim()||x.source.slice(4)}:
          {...x,model:x.model.trim()||assets.find(a=>a.id===x.source)?.name||String(i+1)})
        select(await api<string>('evaluation',{text,reference:reference||null,candidates}))
      })}>{t('Evaluasi','Evaluate')}</button>
      <small>{t('Batas impor 64 MiB dan 10 menit. Gunakan naskah Indonesia yang sama.','Import up to 64 MiB and 10 minutes. Use the same Indonesian script.')}</small>
      {error&&<p role="alert">{error}</p>}
      <h3>{t('Riwayat','History')}</h3>
      <div className="assetList">{history.map(j=><button key={j.id} className={job?.id===j.id?'active':''} onClick={()=>select(j.id)}><span>{j.title}</span><small>{new Date(j.created).toLocaleString()} · {states[j.state]}</small></button>)}</div>
    </aside><section className="panel transcriptResult">
      {job?<><div className="row"><strong className="grow">{states[job.state]} · {job.progress}/{job.total}</strong>
        {['running','queued'].includes(job.state)&&<button onClick={()=>run(()=>api('cancel/'+job.id,{}))}>{t('Batalkan','Cancel')}</button>}
        {report&&<a href={root+'jobs/'+job.id} download="evaluation.json">↓ JSON</a>}</div>
        {job.error&&<p role="alert">{job.error}</p>}
        {report&&<Comparison data={report} t={t}/>}</>:<p>{t('Bandingkan rekaman yang membaca naskah yang sama.','Compare recordings of the same script.')}</p>}
    </section></div></div>
}
