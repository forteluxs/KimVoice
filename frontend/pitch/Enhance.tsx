import {useState} from 'react'
import type {Translate} from '../model'
import type {Asset} from '../post/model'
import {media} from '../api'

const presets={
  light:{denoise:30,declick:true,deess:4,breath:3,presence:1},
  noise:{denoise:60,declick:true,deess:4,breath:3,presence:1},
  clear:{denoise:0,declick:false,deess:0,breath:0,presence:0},
}
type Props={
  t:Translate,asset:Asset,output?:Asset,locked:boolean,ai:boolean,preview:boolean,
  audition:(enhanced:boolean)=>void,use:(id:string)=>void,send:(route:string,payload:object)=>void
}

export function Enhance({t,asset,output,locked,ai,preview,audition,use,send}:Props){
  const [settings,configure]=useState(presets.light)
  const params={...settings,denoise:ai?settings.denoise:0}
  function slider(key:'denoise'|'deess'|'breath'|'presence',label:string,min:number,max:number){
    return <label>{label} · {params[key]} {key==='denoise'?'%':'dB'}
      <input type="range" min={min} max={max} value={params[key]}
        onChange={e=>configure({...settings,[key]:+e.target.value})}/></label>
  }
  return <fieldset className="pitchDetail pitchAuto pitchClean" disabled={locked}>
    <legend>Vocal Enhance · {asset.id.slice(0,6)}</legend>
    <div className="row">
      <button onClick={()=>configure(presets.light)}>{t('Ringan','Light')}</button>
      {ai&&<button onClick={()=>configure(presets.noise)}>{t('Lebih senyap','More denoising')}</button>}
      <button onClick={()=>configure(presets.clear)}>{t('Nolkan efek','Clear effects')}</button>
      <label className="row"><input type="checkbox" checked={settings.declick}
        onChange={e=>configure({...settings,declick:e.target.checked})}/>{t('Redam klik','De-click')}</label>
    </div>
    {ai?slider('denoise','AI · RNNoise',0,100):<small>RNNoise · bash setup-enhance.sh</small>}
    {slider('deess',t('Redam desis','De-ess'),0,12)}
    {slider('breath',t('Redam napas','Breath reduction'),0,12)}
    {slider('presence',t('Kejelasan','Presence'),-4,4)}
    <button className="primary" disabled={!Object.values(params).some(Boolean)}
      onClick={()=>send('pitch/enhance',{asset:asset.id,...params})}>{t('Jernihkan vokal','Enhance vocal')}</button>
    {output&&<div className="row">
      <strong>{t('Render terakhir','Last render')} · {output.id.slice(0,6)}</strong>
      <button aria-pressed={!preview} onClick={()=>audition(false)}>▶ A · {t('Sebelum','Before')}</button>
      <button aria-pressed={preview} onClick={()=>audition(true)}>▶ B · {t('Sesudah','After')}</button>
      <a href={media(output.id)} download="KimVoice-enhanced.wav">WAV ↓</a>
      <button onClick={()=>use(output.id)}>{t('Pakai hasil','Use result')}</button>
    </div>}
    <small>{t('Gunakan pada vokal solo. Dengarkan konsonan dan ujung nada. Pilihan A/B menentukan sumber master. Pakai hasil untuk melanjutkan edit.',
      'Use on solo vocals. Check consonants and note endings. A/B selects the master source. Choose Use result to continue editing.')}</small>
  </fieldset>
}
