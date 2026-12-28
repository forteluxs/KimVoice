import {useEffect,useRef,useState} from 'react'
import {type Film,indexAt,sizes} from './story'
import {renderer} from './render'
import type {Translate} from '../model'

export const fonts=()=>Promise.all([document.fonts.load('120px Bangers'),document.fonts.load('800 39px "Barlow Condensed"')])
export function useUrl(blob?:Blob){
  const [url,set]=useState('')
  useEffect(()=>{
    if(!blob){set('');return}
    const src=URL.createObjectURL(blob)
    set(src)
    return ()=>URL.revokeObjectURL(src)
  },[blob])
  return url
}
export function Preview({film,file,player,t}:{film:Film,file?:Blob,player:React.RefObject<HTMLAudioElement|null>,t:Translate}){
  const canvas=useRef<HTMLCanvasElement>(null)
  const [pos,seek]=useState(0)
  const url=useUrl(file)
  const [w,h]=sizes[film.ratio]
  useEffect(()=>{
    const node=player.current!,paint=renderer(canvas.current!,film)
    let frame=0,alive=true
    function redraw(){
      cancelAnimationFrame(frame)
      paint(node.currentTime)
      if(!node.paused)frame=requestAnimationFrame(redraw)
    }
    function update(){seek(node.currentTime)}
    redraw()
    fonts().then(()=>{if(alive)redraw()})
    node.addEventListener('play',redraw)
    node.addEventListener('seeked',redraw)
    node.addEventListener('timeupdate',update)
    return ()=>{
      alive=false
      cancelAnimationFrame(frame)
      node.removeEventListener('play',redraw)
      node.removeEventListener('seeked',redraw)
      node.removeEventListener('timeupdate',update)
    }
  },[film,player])
  const index=indexAt(film.cues,pos)
  return <div className="mvPreview">
    <div className="mvScreen"><canvas aria-label={t('Pratinjau','Preview')} width={w/2} height={h/2} ref={canvas}/></div>
    <div className="mvBar"><b>{w} × {h} · 30 fps</b><span>{pos.toFixed(1)} / {film.duration.toFixed(1)} s</span></div>
    <audio controls ref={player} src={url||undefined}/>
    <div className="mvTrack">
      <svg viewBox="0 0 200 40" preserveAspectRatio="none" aria-hidden="true">{Array.from({length:200},(_,i)=>{
        const a=film.score.wave,h=Math.min(20,100*(a[Math.floor(a.length*i/200)]||0))
        return <path key={i} d={'M'+i+' '+(20-h)+'v'+2*h}/>
      })}</svg>
      {film.cues.map((cue,i)=><button disabled={!file} key={i} title={cue.text} className={i===index?'active':''} onClick={()=>player.current!.currentTime=cue.start}
        style={{width:100*((film.cues[i+1]?.start??film.duration)-cue.start)/film.duration+'%'}}>{i+1}</button>)}
      <i style={{left:100*pos/film.duration+'%'}}/>
    </div>
  </div>
}
