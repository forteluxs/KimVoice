import {media} from './api'
import type {Translate} from './model'

export type SwapMetrics={before:number,after:number,pitch_error:number|null,start_ms:number,length_ms:number}
export const defaults={preserve_pitch:true,isolate:false,keep_background:false,restoration:'off'}
type Options=typeof defaults

export function VoiceSwap({t,value,set,available,isolation,voice}:{
  t:Translate,value:Options,set:(options:Options)=>void,available:boolean,isolation:boolean,voice:string
}){
  if(!available)return <p>{t('Pasang model lalu muat ulang','Install the model and reload')} · <code>bash setup-voiceswap.sh</code></p>
  return <div className="swapPanel">
    <small>{t('Pakai satu pembicara dan profil milikmu atau berizin. Tempo dan jeda mengikuti rekaman.','Use a single speaker and your own or an authorized profile. Timing and pauses follow the recording.')}</small>
    {voice&&<audio aria-label={t('Contoh profil','Profile preview')} controls preload="none" src={media(voice)}/>}
    <label className="check"><input type="checkbox" checked={value.preserve_pitch} onChange={e=>set({...value,preserve_pitch:e.target.checked})}/>
      {t('Ikuti nada sumber','Follow source pitch')}</label>
    <small>{t('Matikan jika warna suara profil kurang terasa. Nada bisa berubah.','Turn off for a stronger target timbre. Pitch may change.')}</small>
    <label className="check"><input type="checkbox" disabled={!isolation} checked={value.isolate} onChange={e=>set({...value,isolate:e.target.checked,keep_background:false})}/>
      {t('Pisahkan vokal dulu','Isolate vocals first')}</label>
    {!isolation&&<small>{t('Untuk pemisahan vokal','For vocal isolation')} · bash setup-isolation.sh</small>}
    {value.isolate&&<label className="check"><input type="checkbox" checked={value.keep_background} onChange={e=>set({...value,keep_background:e.target.checked})}/>
      {t('Campur kembali latar asli','Mix original background back in')}</label>}
    <label>{t('Pembersihan audio','Audio cleanup')}
      <select value={value.restoration} onChange={e=>set({...value,restoration:e.target.value})}>
        <option value="off">{t('Mati','Off')}</option>
        <option value="click">{t('Redam klik','Reduce clicks')}</option>
        <option value="soft">{t('Redam klik dan lembutkan kresek','Reduce clicks and soften crackle')}</option>
      </select>
    </label>
  </div>
}

export function SwapComparison({t,metrics:m,source,id,name,active,switchTo}:{
  t:Translate,metrics:SwapMetrics,source:string,id:string,name?:string,active:string,switchTo:(key:string)=>void
}){
  return <div className="swapPanel">
    <strong>VoiceSwap · {name??t('Hasil','Result')}</strong>
    <div className="toolset">{[source,id].map(key=><button key={key} aria-pressed={active===key}
      className={active===key?'active':''} onClick={()=>switchTo(key)}>
      {key===id?t('B · Hasil','B · Result'):t('A · Asli','A · Original')}</button>)}</div>
    <small>{t('Kemiripan ke profil (kosinus)','Profile similarity (cosine)')} {m.before} → {m.after}
      {' · '}{t('Selisih nada median','Median pitch error')} {m.pitch_error===null?'—':m.pitch_error+' st'}</small>
    <small>{t('Estimasi vokal sebelum pencampuran','Vocal estimate before mixing')} · {m.start_ms/1000}–{(m.start_ms+m.length_ms)/1000} s</small>
  </div>
}
