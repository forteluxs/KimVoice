import {useEffect,useMemo,useState} from 'react'
import type {Translate} from '../model'
import {plan,presets,type EffectCue,type Preset,type Hit} from './plan'
import {mixEffects} from './audio'
import {Library,useLibrary} from './Library'

const names={
  food:['Iklan makanan','Food commercial'],cinema:['Sinematik','Cinematic'],
  minimal:['Minimal','Minimal'],kids:['Anak-anak','Kids'],comic:['Komik','Motion comic'],
  education:['Edukasi Islami','Islamic education'],social:['Media sosial','Social media']
} as const

type Result=Awaited<ReturnType<typeof mixEffects>>&{hits:Hit[]}
export function useEffects(audio:AudioBuffer|undefined,cues:EffectCue[]){
  const lib=useLibrary()
  const [enabled,toggle]=useState(false),[style,preset]=useState<Preset>('food')
  const [gain,level]=useState(-9),[duck,mask]=useState(true),[layer,stack]=useState(true)
  const {kit,local}=lib
  const request=useMemo(()=>enabled&&audio?{audio,cues,style,gain,duck,layer,kit,local}:null,
    [enabled,audio,cues,style,gain,duck,layer,kit,local])
  const [state,save]=useState<{key:typeof request,result?:Result}>()
  useEffect(()=>{
    if(!request){save(undefined);return}
    const controller=new AbortController()
    const timer=setTimeout(async()=>{
      try{
        const hits=plan(request.cues,request.audio.duration,[...request.kit,...request.local],request.style,request.layer)
        const mix=await mixEffects(request.audio,hits,request.gain,request.duck,controller.signal)
        if(!controller.signal.aborted)save({key:request,result:{...mix,hits}})
      }catch{if(!controller.signal.aborted)save({key:request})}
    },140)
    return ()=>{clearTimeout(timer);controller.abort()}
  },[request])
  const result=state?.key===request?state.result:undefined
  return {lib,enabled,toggle,style,preset,gain,level,duck,mask,layer,stack,result,
    pending:!!request&&state?.key!==request,failed:!!request&&state?.key===request&&!result}
}

export function MotionEffects({fx,cues,change,t}:{fx:ReturnType<typeof useEffects>,cues:EffectCue[],change:(next:EffectCue[])=>void,t:Translate}){
  const [scene,setScene]=useState(0)
  const index=Math.min(scene,cues.length-1)
  const assign=(effect?:string)=>change(cues.map((c,i)=>i===index?{...c,effect}:c))
  const mix=fx.result
  const labels=new Map([...fx.lib.local,...fx.lib.kit].map(s=>[s.id,s.name]))
  return <div className="fxControls">
    <label className="check"><input type="checkbox" checked={fx.enabled} onChange={e=>fx.toggle(e.target.checked)}/>Smart SFX</label>
    {fx.enabled&&<>
      <select aria-label="SFX preset" value={fx.style} onChange={e=>fx.preset(e.target.value as Preset)}>
        {presets.map(p=><option key={p} value={p}>{t(names[p][0],names[p][1])}</option>)}</select>
      <label>SFX · {fx.gain} dB<input type="range" min="-30" max="0" value={fx.gain} onChange={e=>fx.level(+e.target.value)}/></label>
      <label className="check"><input type="checkbox" checked={fx.layer} onChange={e=>fx.stack(e.target.checked)}/>{t('Lapisi transisi','Layer transitions')}</label>
      <label className="check"><input type="checkbox" checked={fx.duck} onChange={e=>fx.mask(e.target.checked)}/>{t('Redam saat audio aktif','Duck under active audio')}</label>
      {fx.pending&&<progress/>}
      {fx.failed&&<small role="alert">{t('Efek tidak tersedia. Pilih ulang atau matikan SFX.','Effect unavailable. Reassign or disable SFX.')}</small>}
      {mix&&<details><summary>{mix.hits.length} SFX · {t('Koreksi puncak','Peak trim')} {(20*Math.log10(mix.trim)).toFixed(1)} dB</summary>
        <small>{t('Puncak sampel','Sample peak')} {mix.peak?(20*Math.log10(mix.peak*mix.trim)).toFixed(1):'−∞'} dBFS</small>
        <div className="fxLog">{mix.hits.map((h,i)=><small key={i}>{h.start.toFixed(3)} s · {h.sound.name}</small>)}</div>
      </details>}
      <select aria-label={t('Adegan SFX','SFX scene')} value={index} onChange={e=>setScene(+e.target.value)}>
        {cues.map((c,i)=><option value={i} key={i}>{i+1} · {c.start.toFixed(2)} s · {c.effect===undefined?'Auto':c.effect===''?'—':labels.get(c.effect)??'?'}</option>)}</select>
      <div className="row"><button onClick={()=>assign()}>Auto</button><button onClick={()=>assign('')}>{t('Tanpa efek','Mute scene')}</button></div>
      <Library lib={fx.lib} t={t} action={t('Ke adegan','To scene')+' '+(index+1)} apply={async s=>assign(s.id)}/>
    </>}
  </div>
}
