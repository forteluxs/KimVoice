import {useCallback,useRef} from 'react'
import type {Translate} from '../model'
import {levelAt,putPoint,type MixerConfig} from './automation'
import type {Mix,Role,Track} from './model'

type Props={
  mix:Mix,labels:Record<Role,string>,active:number,select:(n:number[])=>void,position:number,
  replace:(index:number,patch:Partial<Track>)=>void,t:Translate,config:MixerConfig,
  meters:Map<number,HTMLMeterElement>,seek:(ms:number)=>void
}

function Peak({meters,index}:{meters:Props['meters'],index:number}){
  const attach=useCallback((el:HTMLMeterElement|null)=>{
    if(el){el.value=el.min;meters.set(index,el)}
    else meters.delete(index)
  },[meters,index])
  return <meter ref={attach} min={-60} low={-12} high={0} optimum={-24} max={12} aria-label={'Peak '+(index+1)}/>
}

export function Mixer({mix,labels,active,select,position,replace,t,config,meters,seek}:Props){
  const drag=useRef<{id:number,y:number,db:number,height:number}|null>(null)
  const lane=mix.tracks[active],ms=mix.seconds*1000
  const {minimum,maximum,hz,eqLimit,maxPoints}=config
  const points=lane?.automation??[]
  const value=levelAt(points,position)
  const current=points.find(p=>p.ms===position)
  const y=(db:number)=>(maximum-db)/(maximum-minimum)*100
  const x=(time:number)=>time/ms*1000
  const curve=[{ms:0,db:levelAt(points,0)},...points,{ms,db:levelAt(points,ms)}]
  const setPoint=(db:number)=>replace(active,{automation:putPoint(points,{ms:position,db})})
  return <section className="jpMixer">
    <div className="row"><strong>Mixer</strong><small>{t('Puncak pratinjau per trek · dBFS','Track preview peaks · dBFS')}</small></div>
    <div className="jpChannels">
      {mix.tracks.map((tr,i)=><div className={'jpStrip'+(active===i?' active':'')} key={i}>
        <button aria-pressed={active===i} onClick={()=>select([i,0])}>{i+1} · {labels[tr.role]}</button>
        <Peak meters={meters} index={i}/>
        <label>Gain · {tr.gain} dB<input type="range" min={minimum} max={maximum} step=".5" value={tr.gain}
          onChange={e=>replace(i,{gain:+e.target.value})}/></label>
        <label>Pan · {tr.pan}<input type="range" min="-1" max="1" step=".05" value={tr.pan}
          onChange={e=>replace(i,{pan:+e.target.value})}/></label>
        <div className="row">
          <button aria-pressed={tr.mute} onClick={()=>replace(i,{mute:!tr.mute})}>Mute</button>
          <button aria-pressed={tr.solo} onClick={()=>replace(i,{solo:!tr.solo})}>Solo</button>
        </div>
      </div>)}
    </div>
    {lane&&<>
      <div className="row">
        <strong>EQ · {active+1} · {labels[lane.role]}</strong>
        {hz.map((freq,i)=><label key={freq}>{freq} Hz · {lane.eq?.[i]??0} dB
          <input type="range" min={-eqLimit} max={eqLimit} step=".5" value={lane.eq?.[i]??0}
            onChange={e=>replace(active,{eq:hz.map((_,j)=>i===j?+e.target.value:lane.eq?.[j]??0)})}/></label>)}
        <button disabled={!lane.eq?.some(Boolean)} onClick={()=>replace(active,{eq:hz.map(()=>0)})}>Reset EQ</button>
        <button aria-pressed={lane.fx} title="Gate · EQ · De-esser · Compressor" onClick={()=>replace(active,{fx:!lane.fx})}>Vocal FX</button>
        {config.assist&&<button disabled={lane.fx} aria-pressed={lane.fx||!!lane.compress}
          onClick={()=>replace(active,{compress:!lane.compress})}>{t('Kompresi','Compression')}</button>}
      </div>
      <div className="row"><strong>{t('Otomasi volume','Volume automation')}</strong>
        <output>{(position/1000).toFixed(3)} s · {value.toFixed(1)} dB</output>
        <small>{t('Relatif terhadap gain trek','Relative to track gain')}</small></div>
      <div className="jpEnvelope">
        <svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
          <path d={'M0 '+y(0)+'H1000'} stroke="#ffffff50" strokeDasharray="5 4"/>
          <polyline points={curve.map(p=>x(p.ms)+','+y(p.db)).join(' ')} fill="none" stroke="#76ebcd" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
          <path d={'M'+x(position)+' 0v100'} stroke="#ffce80" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
        </svg>
        <input type="range" aria-label={t('Waktu otomasi','Automation time')} min={0} max={ms} value={position} onChange={e=>seek(+e.target.value)}/>
        {points.map(p=><button key={p.ms} aria-label={p.ms+' ms · '+p.db+' dB'} aria-pressed={current===p}
          style={{left:x(p.ms)/10+'%',top:y(p.db)+'%'}} onClick={()=>seek(p.ms)}
          onPointerDown={e=>{
            if(!e.isPrimary||e.button!==0)return
            e.currentTarget.setPointerCapture(e.pointerId)
            drag.current={id:e.pointerId,y:e.clientY,db:p.db,height:e.currentTarget.parentElement!.clientHeight}
            seek(p.ms)
          }}
          onPointerMove={e=>{
            const d=drag.current
            if(!d||d.id!==e.pointerId)return
            const delta=(d.y-e.clientY)*(maximum-minimum)/d.height
            const db=Math.max(minimum,Math.min(maximum,Math.round((d.db+delta)*10)/10))
            if(db!==p.db)replace(active,{automation:putPoint(points,{ms:p.ms,db})})
          }}
          onLostPointerCapture={()=>{drag.current=null}}/>)}
      </div>
      <div className="row">
        <label>{t('Waktu','Time')} · ms
          <input key={position} type="number" min={0} max={ms} defaultValue={position}
            onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}}
            onBlur={e=>{
              const next=e.currentTarget.valueAsNumber
              if(Number.isInteger(next)&&next>=0&&next<=ms)seek(next)
              else e.currentTarget.value=String(position)
            }}/></label>
        <label>{t('Titik','Point')} · {points.length}/{maxPoints}
          <select value={current?.ms??''} onChange={e=>seek(+e.target.value)}>
            <option disabled value="">—</option>
            {points.map(p=><option value={p.ms} key={p.ms}>{p.ms} ms · {p.db} dB</option>)}
          </select></label>
        <button disabled={!!current||points.length>=maxPoints} onClick={()=>setPoint(Math.round(value*10)/10)}>
          ＋ {t('Titik di kursor','Point at cursor')}</button>
        <label className="grow">{t('Level titik','Point level')} · {current?.db??'—'} dB
          <input type="range" disabled={!current} min={minimum} max={maximum} step=".1" value={current?.db??0}
            onChange={e=>setPoint(+e.target.value)}/></label>
        <button disabled={!current} onClick={()=>replace(active,{automation:points.filter(p=>p!==current)})}>{t('Hapus titik','Delete point')}</button>
      </div>
      <small>{t('Geser kursor, tambahkan titik, lalu tarik titik ke atas atau bawah. Sebelum titik pertama dan setelah titik terakhir, level tetap.','Move the playhead, add a point and drag it vertically. Levels hold outside the first and last points.')}</small>
    </>}
  </section>
}
