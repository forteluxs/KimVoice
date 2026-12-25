import {useEffect,useState} from 'react'
import {api} from './api'
import {narrations,type Translate,type Library} from './model'

type Stats={
  keys:{id:string,name:string,last:string|null}[],hooks:{id:string,url:string}[],
  requests:{at:string,method:string,path:string,client:string,status:number,ms:number}[],
  deliveries:{at:string,job_id:string,status:number,attempts:number}[],
  cpu:number,ram:number,audio_ms:number,processing_ms:number,renders:number
}
type Props={lib:Library,t:Translate,listen:(key:string)=>Promise<void>}
type Ticket={job_id:string,status:string,progress?:number,total?:number,error?:string}
const seconds=(ms:number)=>(ms/1000).toFixed(1)+' s'
const clock=(at:string)=>new Date(at).toLocaleTimeString()

export function Developer({lib,t,listen}:Props){
  const [stats,setStats]=useState<Stats>()
  const [token,setToken]=useState('')
  const [created,show]=useState(false)
  const [message,report]=useState('')
  const [ticket,setTicket]=useState<Ticket>()
  const [model,setModel]=useState('omnivoice')
  const [sending,setSending]=useState(false)
  const [text,write]=useState('Mengapa demikian?')
  const [voice,setVoice]=useState('')
  const [style,setStyle]=useState('original')
  const body={text,model,voice_id:model!=='laras'&&voice?voice:null,style,language:'id'}
  const refresh=async()=>setStats(await api<Stats>('developer'))
  useEffect(()=>{
    let live=true
    const update=async()=>{
      try{const data=await api<Stats>('developer');if(live)setStats(data)}
      catch(e){if(live)report((e as Error).message)}
    }
    void update()
    const id=setInterval(update,5000)
    return ()=>{live=false;clearInterval(id)}
  },[])
  async function call(path:string,payload?:object){
    const res=await fetch('/api/v1/'+path,{method:payload?'POST':'GET',
      headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(payload)})
    const data=await res.json()
    if(!res.ok)throw Error(res.status+' · '+(typeof data.detail==='string'?data.detail:t('Periksa parameter','Check parameters')))
    return data as Ticket
  }
  const waiting=ticket&&['queued','running','stopping'].includes(ticket.status)
  useEffect(()=>{
    if(!waiting||!ticket||!token)return
    const id=setTimeout(()=>void call('jobs/'+ticket.job_id).then(setTicket).catch(e=>{
      setTicket(undefined);report(e.message)
    }),1200)
    return ()=>clearTimeout(id)
  },[ticket,waiting,token])
  async function manage(kind:'keys'|'hooks',value:string,remove=false){
    report('')
    try{
      if(remove){
        await api('developer/'+kind+'/'+value,undefined,'DELETE')
        if(kind==='keys'){setToken('');show(false);setTicket(undefined)}
      }else if(kind==='keys'){
        const key=await api<{token:string}>('developer/keys',{name:value})
        setToken(key.token);show(true)
      }else await api('developer/hooks',{url:value})
      await refresh()
    }catch(e){report((e as Error).message)}
  }
  return <div className="developer">
    <header><h1 className="grow">Developer</h1><a href="/docs" target="_blank" rel="noreferrer">OpenAPI ↗</a></header>
    {message&&<p role="alert" className="notice">{message}</p>}
    <div className="metrics">{[
      ['CPU · KimVoice',(stats?.cpu??0)+'%'],['RAM',(stats?.ram??0)+' MiB'],
      [t('Durasi audio','Audio duration'),seconds(stats?.audio_ms??0)],
      [t('Waktu render','Render time'),seconds(stats?.processing_ms??0)]
    ].map(([label,value])=><div key={label}><small>{label}</small><strong>{value}</strong></div>)}</div>
    <div className="devcols"><section>
      <h2>{t('Uji API','API playground')}</h2>
      <label>{t('Token akses','Bearer token')}<input autoComplete="off" type={created?'text':'password'} value={token}
        onChange={e=>{show(false);setToken(e.target.value.trim())}}/></label>
      {created&&<div className="row"><small className="grow">{t('Salin sekarang. Kunci ini hanya ditampilkan sekali.','Copy now. This key is shown once.')}</small>
        <button onClick={async()=>{await navigator.clipboard.writeText(token);show(false)}}>{t('Salin','Copy')}</button></div>}
      <div className="pair">
        <label>Model<select value={model} onChange={e=>setModel(e.target.value)}><option value="omnivoice">OmniVoice</option>{lib.providers?.includes('voxcpm2')&&<option value="voxcpm2">VoxCPM2 · CPU</option>}{lib.providers?.includes('laras')&&<option value="laras">Laras · {t('lokal','local')}</option>}</select></label>
        <label>{t('Suara','Voice')}<select value={model==='laras'?'':voice} disabled={model==='laras'} onChange={e=>setVoice(e.target.value)}>
          <option value="">{t('Bawaan','Default')}</option>{lib.voices.filter(v=>!v.archived).map(v=><option key={v.id} value={v.id}>{v.name}</option>)}</select></label>
      </div>
      <label>{t('Gaya narasi','Narration style')}<select value={style} onChange={e=>setStyle(e.target.value)}>
        {Object.entries(narrations).map(([id,[a,b]])=><option key={id} value={id}>{t(a,b)}</option>)}</select></label>
      <label>{t('Naskah Indonesia','Indonesian script')}<textarea rows={3} value={text} onChange={e=>write(e.target.value)}/></label>
      <details><summary>POST /api/v1/speech</summary><pre>{JSON.stringify(body,null,2)}</pre></details>
      <div className="row"><button className="primary" disabled={!token||!text.trim()||!!waiting||sending} onClick={async()=>{
        report('');setSending(true)
        try{setTicket(await call('speech',body))}catch(e){report((e as Error).message)}finally{setSending(false)}
      }}>{t('Kirim permintaan','Send request')}</button>
      {ticket?.status==='done'&&<button onClick={()=>listen(ticket.job_id)}>▶ {t('Buka hasil','Open result')}</button>}</div>
      {ticket&&<pre>{JSON.stringify(ticket,null,2)}</pre>}
    </section>
    <div><section>
      <h2>{t('Kunci & aplikasi','Keys & apps')}</h2>
      <form onSubmit={e=>{e.preventDefault();void manage('keys',String(new FormData(e.currentTarget).get('name')));e.currentTarget.reset()}}>
        <label>{t('Nama aplikasi','App name')}<input required name="name" maxLength={150} placeholder="KimvidGen"/></label>
        <button>{t('Buat kunci','Create key')}</button>
      </form>
      {stats?.keys.map(k=><div className="row" key={k.id}><div className="grow"><strong>{k.name}</strong> · <small>{k.last?clock(k.last):'—'}</small></div>
        <button onClick={()=>void manage('keys',k.id,true)}>{t('Cabut','Revoke')}</button></div>)}
    </section><section>
      <h2>Webhook</h2><small>{t('Lokal saja. Mengirim ID dan status akhir tanpa naskah.','Loopback only. Sends IDs and final state without scripts.')}</small>
      <form onSubmit={e=>{e.preventDefault();void manage('hooks',String(new FormData(e.currentTarget).get('url')));e.currentTarget.reset()}}>
        <label>URL<input required name="url" type="url" placeholder="http://127.0.0.1:5678/webhook/voice"/></label>
        <button>{t('Tambahkan','Add')}</button>
      </form>
      {stats?.hooks.map(h=><div className="row" key={h.id}><code className="grow">{h.url}</code>
        <button onClick={()=>void manage('hooks',h.id,true)}>{t('Matikan','Disable')}</button></div>)}
      {stats?.deliveries.slice(0,5).map((d,i)=><small key={i}>{clock(d.at)} · {d.job_id.slice(0,8)} · HTTP {d.status||t('luring','offline')} · {d.attempts}×</small>)}
    </section></div></div>
    <section><h2>{t('Permintaan terbaru','Recent requests')}</h2>
      {!stats?.requests.length&&<small>{t('Belum ada permintaan v1.','No v1 requests yet.')}</small>}
      {stats?.requests.slice(0,15).map((r,i)=><div className="row" key={i}><small>{clock(r.at)}</small>
        <strong>{r.client}</strong><code className="grow">{r.method} {r.path}</code><small>{r.ms} ms</small>
        <strong className={r.status>=400?'caution':''}>{r.status}</strong></div>)}
    </section>
  </div>
}
