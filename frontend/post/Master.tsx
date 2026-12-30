import {sendToMotion} from '../motion/selection'
import {useRef,useEffect,useState} from 'react'
import type {Translate} from '../model'
import {media,root} from '../api'
import {MasterReadout,type MasterInfo} from './Mastering'
export type Report={mastering?:MasterInfo,lufs:number,true_peak:number,rms:number,limited:boolean,hot_end:boolean}

export function Master({id,report,t}:{id:string,report:Report & {before?:Report},t:Translate}){
  const player=useRef<HTMLAudioElement>(null),canvas=useRef<HTMLCanvasElement>(null)
  const [original,setOriginal]=useState(false)
  const stats=original&&report.before?report.before:report
  const monitor=useRef<GainNode|null>(null)
  const [match,setMatch]=useState(true)
  const trim=match&&report.before?Math.min(report.lufs,report.before.lufs)-stats.lufs:0
  const volume=useRef(1)
  useEffect(()=>{
    volume.current=10**(trim/20)
    if(monitor.current)monitor.current.gain.value=volume.current
  },[trim])
  function compare(before:boolean){
    const audio=player.current!
    if(before===original)return
    const position=audio.currentTime,playing=!audio.paused
    audio.src=before?root+'post/comparisons/'+id:media(id)
    audio.currentTime=position
    setOriginal(before)
    if(playing)void audio.play().catch(()=>{/* Native controls allow retry. */})
  }
  useEffect(()=>{
    const audio=player.current!,paint=canvas.current!.getContext('2d')!
    let ctx:AudioContext|undefined,scope:AnalyserNode,frame=0
    const data=new Uint8Array(128)
    function draw(){
      scope.getByteFrequencyData(data)
      paint.clearRect(0,0,256,60)
      paint.fillStyle='#9470eb'
      data.forEach((v,i)=>paint.fillRect(2*i,60,1,-v/4.25))
      if(!audio.paused)frame=requestAnimationFrame(draw)
    }
    audio.onplay=()=>{
      if(!ctx){
        ctx=new AudioContext();scope=ctx.createAnalyser();scope.fftSize=256
        monitor.current=ctx.createGain()
        monitor.current.gain.value=volume.current
        ctx.createMediaElementSource(audio).connect(monitor.current).connect(scope).connect(ctx.destination)
      }
      void ctx.resume();cancelAnimationFrame(frame);draw()
    }
    return ()=>{audio.onplay=null;monitor.current=null;cancelAnimationFrame(frame);void ctx?.close()}
  },[])
  return <div className="jpBox">
    {report.before&&<div className="row">
      <button aria-pressed={original} onClick={()=>compare(true)}>A · {t('Mix awal','Input mix')}</button>
      <button aria-pressed={!original} onClick={()=>compare(false)}>B · Mix Assist</button>
      <label><input type="checkbox" checked={match} onChange={e=>setMatch(e.target.checked)}/>
        {t('Samakan kenyaringan','Match loudness')} · {trim.toFixed(2)} dB</label>
    </div>}
    {stats.mastering&&<MasterReadout info={stats.mastering} t={t}/>}
    <div className="row"><strong>Master · {id.slice(0,8)}</strong><span>{stats.lufs} LUFS · {stats.true_peak} dBTP · {stats.rms} dB RMS</span>
      {stats.limited&&<em>{t('Gain dibatasi oleh puncak','Peak limited gain')}</em>}
      {stats.hot_end&&<em>{t('Cek fade akhir','Check ending fade')}</em>}</div>
    <div className="row"><audio controls src={media(id)} ref={player}/><canvas width="256" height="60" ref={canvas}/>
      <a href="#motion" onClick={()=>sendToMotion({job:id,before:original})}>
        Motion Studio{report.before?(original?' · A':' · B'):''} →</a>
      {['wav','mp3','flac','zip'].map(ext=><a key={ext} href={root+'post/exports/'+id+'.'+ext} download>{ext==='zip'?'Stems ↓':ext.toUpperCase()+' ↓'}</a>)}</div>
  </div>
}
