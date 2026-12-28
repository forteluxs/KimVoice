import {useEffect,useState} from 'react'
import {api} from '../api'
import type {Job,Translate} from '../model'
import {duration,progressLabel,type LiveMusic} from './progress'

function useLiveMusic(id?:string){
  const [status,set]=useState<{id:string,live?:LiveMusic,offline?:boolean}>()
  useEffect(()=>{
    if(!id)return
    let active=true,timer=0,request:AbortController
    async function poll(key:string){
      request=new AbortController()
      const timeout=window.setTimeout(()=>request.abort(),5000)
      try{
        const live=await api<LiveMusic>('post/music/live/'+key,undefined,'GET',request.signal)
        if(active)set({id:key,live})
      }catch{
        if(active)set({id:key,offline:true})
      }finally{
        clearTimeout(timeout)
        if(active)timer=window.setTimeout(()=>poll(key),2000)
      }
    }
    void poll(id)
    return ()=>{active=false;clearTimeout(timer);request.abort()}
  },[id])
  return status?.id===id?status:undefined
}

export function JobProgress({job,t}:{job:Job,t:Translate}){
  const [now,clock]=useState(Date.now)
  useEffect(()=>{
    const timer=window.setInterval(()=>clock(Date.now()),1000)
    return ()=>clearInterval(timer)
  },[])
  const music=job.kind==='music'
  const status=useLiveMusic(music&&job.state==='running'?job.id:undefined)
  const live=status?.live
  const age=Math.max(0,Math.floor((now-Date.parse(job.created))/1000))
  const percent=Math.floor(100*job.progress/Math.max(1,job.total))
  const stage=progressLabel(job,t,live)
  const measurable=percent>0&&(!music||live?.stage==='streaming')
  return <div className="jpProgress">
    <div className="row">
      <strong className="grow">{job.title}</strong>
      <span role="status">{status?.offline?t('Monitor terputus · mencoba lagi','Monitor offline · reconnecting'):stage}</span>
      <button disabled={job.state==='stopping'} onClick={()=>api('cancel/'+job.id,{})}>{t('Batalkan','Cancel')}</button>
    </div>
    <progress aria-label={stage} value={measurable?job.progress:undefined} max={job.total}/>
    <div className="row">
      {measurable&&<b>{percent}% {music&&t('audio diterima','audio received')}</b>}
      <small>{t('Sejak dikirim','Submitted')} · {duration(age)}</small>
      {live&&<>
        <small>{live.eta===null?t('Melewati perkiraan awal','Past initial estimate'):
          t('Perkiraan sisa','Est. remaining')+' ≈ '+duration(live.eta)}</small>
        <small>{live.cores} core · {live.steps} {t('langkah','steps')}</small>
      </>}
    </div>
    {live?.cpu!=null&&<div className="row">
      <small>CPU ACE · {(live.cpu/100).toFixed(1)} / {live.cores} core</small>
      {live.rss_mb!=null&&<small>RAM ACE · {(live.rss_mb/1024).toFixed(1)} GiB</small>}
      {live.available_mb!=null&&<small>{t('RAM tersedia','Available RAM')} · {(live.available_mb/1024).toFixed(1)} GiB</small>}
    </div>}
    {live?.attempt===2&&<small>{t('Percobaan kedua dengan beban lebih ringan','Retrying with reduced settings')} · {live.previous_error}</small>}
    {live?.stage==='inference'&&<small>{t('Persentase muncul saat audio pertama diterima.','The percentage appears when the first audio arrives.')}</small>}
  </div>
}
