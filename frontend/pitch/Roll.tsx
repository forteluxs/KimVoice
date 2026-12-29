import {useEffect,useMemo,useRef,useState} from 'react'
import {label,trace,type Analysis,type Changes,type Note} from './model'
import type {Translate} from '../model'

const row=28
type Props={analysis:Analysis,changes:Changes,note:Note,group:Note[],select:(n:Note,extend:boolean)=>void,
  begin:()=>void,finish:()=>void,loop:boolean,start:number,end:number,
  setPitch:(n:Note,amount:number)=>void,time:number,t:Translate,locked:boolean}
export function Roll({analysis:a,changes,note,group,select,setPitch,time,t,locked,begin,finish,loop,start,end}:Props){
  const [scale,zoom]=useState(135)
  const drag=useRef<{y:number,start:number,i:number}|undefined>(undefined)
  const scroller=useRef<HTMLDivElement>(null)
  const selected=new Set(group.map(n=>n.i))
  const high=Math.ceil(Math.max(...a.notes.map(n=>n.sung)))+3
  const low=Math.floor(Math.min(...a.notes.map(n=>n.sung)))-3
  const height=row*(high-low+1),width=Math.ceil(scale*a.seconds)
  const path=useMemo(()=>trace(a.curve,a.rate,scale,high,row),[a,scale,high])
  useEffect(()=>{
    const box=scroller.current!
    const x=note.start*scale,y=(high-note.sung)*row
    if(x<box.scrollLeft||x>box.scrollLeft+box.clientWidth-110)box.scrollLeft=Math.max(0,x-box.clientWidth*.35)
    if(y<box.scrollTop||y>box.scrollTop+box.clientHeight-68)box.scrollTop=Math.max(0,y-box.clientHeight*.5)
  },[note,scale,high])
  return <>
    <div className="row"><strong>{a.notes.length} {t('nada','notes')}</strong><small className="grow">{a.detector.toUpperCase()} · {a.rate} Hz · {a.seconds.toFixed(2)} s</small>
      <button disabled={scale<=75} aria-label={t('Perkecil','Zoom out')} onClick={()=>zoom(scale-60)}>−</button>
      <button disabled={scale>=375} aria-label={t('Perbesar','Zoom in')} onClick={()=>zoom(scale+60)}>＋</button>
    </div>
    <div className="pitchScroll" ref={scroller}>
      <div style={{width:width+50,position:'relative'}}>
        <div className="pitchRuler">{Array.from({length:Math.ceil(a.seconds)},(_,i)=><span key={i} style={{left:50+i*scale}}>{i}s</span>)}</div>
        <div style={{display:'flex'}}>
          <div className="pitchKeys">{Array.from({length:high-low+1},(_,i)=><div key={i} style={{height:row}}>{label(high-i)}</div>)}</div>
          <svg width={width} height={height} style={{flex:'none'}} aria-label="Piano roll">
            {Array.from({length:high-low+1},(_,i)=><rect key={i} x={0} y={row*i} width={width} height={row-1} fill={label(high-i).includes('♯')?'#1e1b28':'#262333'}/>)}
            {Array.from({length:Math.ceil(a.seconds*2)},(_,i)=><path key={i} d={'M'+i*scale/2+' 0v'+height} stroke={i%2?'#ffffff09':'#ffffff20'}/>)}
            {loop&&<rect x={start*scale} width={(end-start)*scale} height={height} fill="#69dac2" opacity=".12"/>}
            <path fill="none" stroke="#fba988" strokeWidth={1.6} d={path}/>
            {a.notes.map(n=>{
              const cents=changes[n.i]?.shift||0
              const w=Math.max(3,(n.end-n.start)*scale-1)
              const color=n.i===note.i?'#ffcf72':selected.has(n.i)?'#85caff':changes[n.i]?'#67edc4':'#c4aeff'
              return <g key={n.i} transform={'translate('+n.start*scale+' '+((high-n.sung-cents/100)*row+3)+')'}
                role="button" tabIndex={0} aria-pressed={selected.has(n.i)} aria-label={n.nearest+' · '+n.start+' s'}
                onPointerDown={e=>{
                  if(locked||!e.isPrimary||e.button!==0)return
                  e.currentTarget.setPointerCapture(e.pointerId)
                  drag.current={y:e.clientY,start:cents,i:n.i}
                  select(n,e.shiftKey);begin()
                }}
                onPointerMove={e=>{
                  const d=drag.current
                  if(!locked&&d&&d.i===n.i)setPitch(n,d.start+(d.y-e.clientY)*100/row)
                }}
                onLostPointerCapture={()=>{drag.current=undefined;finish()}}
                onKeyDown={e=>{
                  if(locked||!['Enter',' ','ArrowUp','ArrowDown'].includes(e.key))return
                  e.preventDefault();select(n,e.shiftKey&&!e.key.startsWith('Arrow'))
                  if(e.key.startsWith('Arrow'))setPitch(n,cents+(e.key==='ArrowUp'?1:-1)*(e.shiftKey?10:1))
                }}>
                <rect width={w} height={row-6} fill={color} fillOpacity={.72} stroke={color} rx={5}/>
                {w>26&&<text x={4} y={15} fontSize={11} fill="#15121d">{n.nearest}</text>}
              </g>
            })}
            <path d={'M'+time*scale+' 0v'+height} stroke="#fff" strokeWidth={2} pointerEvents="none"/>
          </svg>
        </div>
      </div>
    </div>
  </>
}
