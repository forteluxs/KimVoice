import {useState} from 'react'
import type {Translate,Voice} from '../model'
import type {Asset} from '../post/model'

export type Features={swap:boolean,isolation:boolean,enhance?:boolean,rnnoise?:boolean}
export function Production({t,asset,clean,preview,chooseMaster,voices,features,busy,dirty,send}:{
  t:Translate,asset:Asset,clean?:Asset,preview?:boolean,chooseMaster:(b:boolean)=>void,voices:Voice[],features:Features,busy:boolean,dirty:boolean,
  send:(route:string,payload:object)=>void
}){
  const [voice,choose]=useState(''),[gain,level]=useState(0),[lufs,target]=useState(-16)
  const [include,toggle]=useState(true)
  const master=preview&&clean?clean:asset
  const profiles=voices.filter(v=>!v.archived)
  return <>
    <fieldset className="pitchDetail pitchAuto" disabled={busy||dirty}>
      <legend>{t('Produksi vokal','Vocal production')} · {asset.id.slice(0,6)}</legend>
      {!asset.backing&&features.isolation&&<button onClick={()=>send('pitch/split',{asset:asset.id})}>
        {t('Pisahkan vokal','Isolate vocal')}</button>}
      {features.swap?<><label>{t('Profil suara','Voice profile')}
        <select value={voice} onChange={e=>choose(e.target.value)}>
          <option value="">{t('Pilih profil','Choose profile')}</option>
          {profiles.map(v=><option key={v.id} value={v.id}>{v.name}</option>)}
        </select></label>
        <button disabled={!profiles.some(v=>v.id===voice)} onClick={()=>send('post/music/swap',
          {asset:asset.id,voice,isolate:false,keep_background:false})}>VoiceSwap β</button>
        {!profiles.length&&<small>{t('Tambahkan profil dengan rekaman di pustaka suara.','Add a recorded profile to the voice library.')}</small>}
      </>:<small>VoiceSwap · bash setup-voiceswap.sh</small>}
      <small>{dirty?t('Render koreksi dulu.','Render your edits first.'):
        t('Gunakan vokal solo untuk VoiceSwap. Analisis lagi setelah ganti suara.','Use solo vocals for VoiceSwap. Analyze again after conversion.')}</small>
    </fieldset>
    <fieldset className="pitchDetail pitchAuto" disabled={busy||dirty}>
      <legend>Master · {master.name} · {master.id.slice(0,6)}</legend>
      {clean&&<label>{t('Sumber master','Master source')}
        <select value={master.id} onChange={e=>chooseMaster(e.target.value===clean.id)}>
          <option value={asset.id}>A · {asset.name} · {asset.id.slice(0,6)}</option>
          <option value={clean.id}>B · {clean.name} · {clean.id.slice(0,6)}</option>
        </select>
      </label>}
      {master.backing&&<label className="row"><input type="checkbox" checked={include}
        onChange={e=>toggle(e.target.checked)}/>{t('Sertakan pengiring','Include backing')} · {master.backing.mix.slice(0,6)}</label>}
      <label>Gain · {gain} dB<input type="range" min="-12" max="12" step=".5" value={gain} onChange={e=>level(+e.target.value)}/></label>
      <label>Target · {lufs} LUFS<input type="range" min="-24" max="-10" value={lufs} onChange={e=>target(+e.target.value)}/></label>
      <button className="primary" onClick={()=>send('pitch/master',{asset:master.id,gain,lufs,backing:!!master.backing&&include})}>
        {t('Buat master','Create master')}</button>
    </fieldset>
  </>
}
