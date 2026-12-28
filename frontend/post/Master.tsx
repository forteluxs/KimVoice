import {useRef,useEffect} from 'react'
import type {Translate} from '../model'
import {media,root} from '../api'
export type Report={lufs:number,true_peak:number,rms:number,limited:boolean,hot_end:boolean}

export function Master({id,report,t}:{id:string,report:Report,t:Translate}){
  const player=useRef<HTMLAudioElement>(null),canvas=useRef<HTMLCanvasElement>(null)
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
        ctx.createMediaElementSource(audio).connect(scope).connect(ctx.destination)
      }
      void ctx.resume();cancelAnimationFrame(frame);draw()
    }
    return ()=>{audio.onplay=null;cancelAnimationFrame(frame);void ctx?.close()}
  },[])
  return <div className="jpBox">
    <div className="row"><strong>Master · {id.slice(0,8)}</strong><span>{report.lufs} LUFS · {report.true_peak} dBTP · {report.rms} dB RMS</span>
      {report.limited&&<em>{t('Gain dibatasi oleh puncak','Peak limited gain')}</em>}
      {report.hot_end&&<em>{t('Cek fade akhir','Check ending fade')}</em>}</div>
    <div className="row"><audio controls src={media(id)} ref={player}/><canvas width="256" height="60" ref={canvas}/>
      {['wav','mp3','flac','zip'].map(ext=><a key={ext} href={root+'post/exports/'+id+'.'+ext} download>{ext==='zip'?'Stems ↓':ext.toUpperCase()+' ↓'}</a>)}</div>
  </div>
}
