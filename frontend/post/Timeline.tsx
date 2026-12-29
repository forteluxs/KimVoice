import {Mixer} from './Mixer'
import type {MixerConfig} from './automation'
import type {Translate} from '../model'
import {clamp,crossfade,fit,roles,split,track,type Asset,type Clip,type Mix,type Track} from './model'

type Props={config?:MixerConfig,meters:Map<number,HTMLMeterElement>,seek:(ms:number)=>void,mix:Mix,assets:Asset[],position:number,selected:number[],select:(p:number[])=>void,
  change:(patch:Partial<Mix>)=>void,t:Translate}

export function Timeline({config,meters,seek,mix,assets,position,selected,select,change,t}:Props){
  const ms=mix.seconds*1000
  const labels={vo:t('Narasi','VO'),sing:t('Vokal','Vocal'),music:t('Musik','Music'),sfx:'SFX'}
  const [i,j]=selected
  const lane=mix.tracks[i],clip=lane?.clips[j]
  const asset=(c:Clip)=>assets.find(a=>a.id===c.asset)
  const source=clip&&asset(clip)?.duration
  const replace=(index:number,p:Partial<Track>)=>change({tracks:mix.tracks.map((tr,n)=>n===index?{...tr,...p}:tr)})
  function swap(count:number,...items:Clip[]){
    const clips=[...lane.clips]
    clips.splice(j,count,...items);replace(i,{clips})
  }
  const pair=clip&&lane.clips[j+1]&&crossfade(clip,lane.clips[j+1],ms)
  const parts=source?split(clip,position,source):[]
  const fields={start:t('Mulai','Start'),offset:t('Pangkas awal','Trim in'),length:t('Durasi','Length'),attack:'Fade in',release:'Fade out'}
  return <>
    <div className="jpBoard">
      <div className="jpRuler" aria-hidden="true">{Array.from({length:6},(_,k)=><span key={k}>{mix.seconds*k/5}s</span>)}</div>
      {mix.tracks.map((tr,index)=><div key={index} className={'jpLane '+tr.role+(index===i?' chosen':'')}>
        <button onClick={()=>select([index,0])}>{index+1} · {labels[tr.role]}</button>
        <button aria-label={'Mute '+(index+1)} aria-pressed={tr.mute} onClick={()=>replace(index,{mute:!tr.mute})}>M</button>
        <button aria-label={'Solo '+(index+1)} aria-pressed={tr.solo} onClick={()=>replace(index,{solo:!tr.solo})}>S</button>
        <div className="jpRail" style={{backgroundSize:(100/mix.seconds)+'% 100%'}} onDragOver={e=>e.preventDefault()} onDrop={e=>{
          e.preventDefault()
          if((index!==i&&tr.clips.length>=64)||!clip||e.dataTransfer.getData('text/plain')!=='jp-move')return
          const rect=e.currentTarget.getBoundingClientRect()
          const start=clamp(Math.round((e.clientX-rect.left)/rect.width*ms),0,ms-clip.length)
          const tracks=mix.tracks.map(x=>({...x,clips:[...x.clips]}))
          tracks[i].clips.splice(j,1)
          const k=index===i?j:tracks[index].clips.length
          tracks[index].clips.splice(k,0,{...clip,start})
          select([index,k]);change({tracks})
        }}>
          {tr.clips.map((c,k)=><button draggable key={k} aria-pressed={index===i&&j===k} title={asset(c)?.name}
            style={{left:c.start/ms*100+'%',width:c.length/ms*100+'%'}} onDragStart={e=>{select([index,k]);e.dataTransfer.setData('text/plain','jp-move')}}
            onClick={()=>select([index,k])}>{c.loop?'↻ ':''}{asset(c)?.name||'?'}</button>)}
          <i style={{left:position/ms*100+'%'}}/>
        </div>
      </div>)}
    </div>
    <div className="row">
      {roles.map(role=><button key={role} disabled={mix.tracks.length>=12} onClick={()=>{select([mix.tracks.length,0]);change({tracks:[...mix.tracks,track(role)]})}}>＋ {labels[role]}</button>)}
      {lane&&!config&&<><label>Gain · {lane.gain} dB<input type="range" min="-60" max="12" value={lane.gain} onChange={e=>replace(i,{gain:+e.target.value})}/></label>
      <label>Pan · {lane.pan}<input type="range" min="-1" max="1" step=".05" value={lane.pan} onChange={e=>replace(i,{pan:+e.target.value})}/></label>
      <button aria-pressed={lane.fx} title="Gate · EQ · De-esser · Compressor" onClick={()=>replace(i,{fx:!lane.fx})}>Vocal FX</button>
      </>}
      {lane&&<button disabled={mix.tracks.length<=1} onClick={()=>{select([0,0]);change({tracks:mix.tracks.filter((_,k)=>k!==i)})}}>{t('Hapus trek','Remove track')}</button>}
    </div>
    {clip&&<div className="row jpEdit">
      {lane.clips.length>1&&<label>{t('Klip','Clip')}<select value={j} onChange={e=>select([i,+e.target.value])}>
        {lane.clips.map((c,k)=><option value={k} key={k}>{k+1} · {asset(c)?.name}</option>)}</select></label>}
      {source&&(Object.keys(fields) as (keyof typeof fields)[]).map(field=><label key={field}>{fields[field]} · ms
        <input key={clip[field]} type="number" min={0} defaultValue={clip[field]}
          onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}}
          onBlur={e=>{
            const next=fit({...clip,[field]:Math.round(+e.target.value)},ms,source)
            e.currentTarget.value=String(next[field])
            if(next[field]!==clip[field])swap(1,next)
          }}/></label>)}
      {source&&<button aria-pressed={clip.loop} onClick={()=>swap(1,fit({...clip,loop:!clip.loop,length:clip.loop?clip.length:ms},ms,source))}>↻ Loop</button>}
      <button disabled={parts.length!==2||lane.clips.length>=64} onClick={()=>swap(1,...parts)}>{t('Belah di kursor','Split at cursor')}</button>
      <button disabled={!pair} onClick={()=>pair&&swap(2,...pair)}>Crossfade</button>
      <button onClick={()=>{swap(1);select([i,0])}}>{t('Hapus klip','Delete clip')}</button>
    </div>}
    {config&&<Mixer active={i} {...{config,meters,seek,mix,labels,select,position,replace,t}}/>}
  </>
}
