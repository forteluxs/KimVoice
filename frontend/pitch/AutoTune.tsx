import {MAX_EDITS} from './model'
import {useMemo,useState} from 'react'
import type {Translate} from '../model'
import type {Note,Changes,Comparison} from './model'
import {detect,propose,roots,type Mode,type Scale} from './tuning'

type Props={reference?:Comparison,notes:Note[],changes:Changes,locked:boolean,t:Translate,apply:(c:Changes)=>void}
export function AutoTune({reference,notes,changes,locked,t,apply}:Props){
  const detected=useMemo(()=>detect(notes),[notes])
  const [scale,setScale]=useState<Scale|null>(null)
  const [strength,setStrength]=useState(50),[threshold,setThreshold]=useState(15)
  const suggested=propose(notes,changes,scale,strength,threshold,reference)
  const count=Object.keys(suggested).length
  const limit=count+Object.keys(changes).length>MAX_EDITS
  const name=({root,mode}:Scale)=>roots[root]+' '+(mode==='major'?t('mayor','major'):t('minor','minor'))
  return <fieldset className="pitchDetail pitchAuto" disabled={locked}>
    <legend>{reference?'Tune to Reference':'Auto-Tune'}</legend>
    {!reference&&<>
    <div className="pitchGuess">
      <small>{t('Estimasi vokal','Vocal estimate')}</small>
      {detected?<div className="row">
        <button onClick={()=>setScale(detected.best)}>{name(detected.best)}</button>
        {detected.ambiguous&&<button onClick={()=>setScale(detected.alternate)}>{name(detected.alternate)}</button>}
      </div>:<div>{t('Nada belum cukup jelas','Key unclear')}</div>}
    </div>
    <label>{t('Tangga nada','Scale')}
      <select value={scale?.mode||'chromatic'} onChange={e=>setScale(e.target.value==='chromatic'?null:{
        root:scale?.root??detected?.best.root??0,mode:e.target.value as Mode})}>
        <option value="chromatic">{t('Kromatis','Chromatic')}</option>
        <option value="major">{t('Mayor','Major')}</option>
        <option value="minor">{t('Minor','Minor')}</option>
      </select>
    </label>
    {scale&&<label>{t('Nada dasar','Root')}<select value={scale.root} onChange={e=>setScale({...scale,root:+e.target.value})}>
      {roots.map((r,i)=><option key={r} value={i}>{r}</option>)}
    </select></label>}
    </>}
    <label>{t('Kekuatan','Strength')} · {strength}%
      <input type="range" min={0} max={100} value={strength} onChange={e=>setStrength(+e.target.value)}/></label>
    <label>{t('Ambang','Threshold')} · {threshold} ct
      <input type="range" min={5} max={40} value={threshold} onChange={e=>setThreshold(+e.target.value)}/></label>
    <button className="primary" disabled={!count||limit} onClick={()=>apply(suggested)}>{t('Terapkan','Apply')} · {count}</button>
    {reference&&count>0&&<details className="pitchPairs">
      <summary>{t('Tinjau usulan','Review suggestions')} · {count}</summary>
      {notes.filter(n=>suggested[n.i]).map(n=><div key={n.i}>#{n.i+1} · {n.nearest} · {n.start.toFixed(3)} s → {suggested[n.i].shift} ct</div>)}
    </details>}
    <small>{limit?t('Maksimal 512 perubahan','Maximum 512 edits'):t('Hanya nada stabil yang belum diedit. Klik Render koreksi untuk mendengar hasilnya.','Only stable, unedited notes. Render edits to audition the result.')}</small>
  </fieldset>
}
