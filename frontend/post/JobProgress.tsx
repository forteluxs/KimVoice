import {useEffect,useState} from 'react'
import {api} from '../api'
import type {Job,Translate} from '../model'

export function JobProgress({job,t}:{job:Job,t:Translate}){
  const [now,clock]=useState(Date.now)
  useEffect(()=>{
    const timer=window.setInterval(()=>clock(Date.now()),1000)
    return ()=>clearInterval(timer)
  },[])
  const age=Math.max(0,Math.floor((now-Date.parse(job.created))/1000))
  const time=Math.floor(age/60)+'m '+String(age%60).padStart(2,'0')+'s'
  const percent=Math.floor(100*job.progress/Math.max(1,job.total))
  const stage=job.state==='queued'?t('Menunggu','Queued'):job.state==='stopping'?t('Menghentikan','Stopping'):
    job.kind==='music'&&job.total>=100?
      'Take '+Math.min(Math.floor(job.progress/100)+1,job.total/100)+'/'+job.total/100+
        (job.progress%100===0&&percent<100?t(' · Menunggu audio pertama',' · Waiting for first audio'):''):
      t('Diproses','Running')
  return <div className="row jpProgress" role="status">
    <strong>{job.title}</strong><span>{stage} · {percent}%</span>
    <progress className="grow" value={job.progress||undefined} max={job.total}/>
    <small>{t('Sejak dikirim','Submitted')} · {time}</small>
    <button disabled={job.state==='stopping'} onClick={()=>api('cancel/'+job.id,{})}>{t('Batalkan','Cancel')}</button>
  </div>
}
