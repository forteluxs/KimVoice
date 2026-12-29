import {MAX_EDITS} from './model'
import {useState} from 'react'
import type {Translate} from '../model'
import type {Changes,Analysis} from './model'
import {draftKey,readDraft,serialize} from './draft'

type Props={analysis:Analysis,changes:Changes,apply:(changes:Changes)=>void,t:Translate,locked:boolean}
export function DraftControls({analysis,changes,apply,t,locked}:Props){
  const key=draftKey(analysis)
  const [saved,setSaved]=useState(()=>{
    try{return localStorage.getItem(key)}catch{return null}
  })
  const [error,warn]=useState(false)
  const current=serialize(changes)
  const count=Object.keys(changes).length
  function save(){
    try{
      localStorage.setItem(key,current)
      setSaved(current);warn(false)
    }catch{warn(true)}
  }
  function restore(){
    try{
      const raw=localStorage.getItem(key)
      if(!raw)throw Error('missing')
      apply(readDraft(raw,analysis));setSaved(raw);warn(false)
    }catch{warn(true)}
  }
  return <div className="row">
    <button disabled={locked||!count||count>MAX_EDITS||saved===current} onClick={save}>
      {saved===current?t('Draf tersimpan','Draft saved'):saved?t('Perbarui draf','Update draft'):t('Simpan draf','Save draft')}</button>
    {saved&&<button disabled={locked||saved===current} onClick={restore}>{t('Buka draf','Load draft')}</button>}
    {error?<small role="alert">{t('Draf gagal. Periksa penyimpanan browser atau simpan ulang.','Draft unavailable. Check browser storage or save again.')}</small>:
      <small>{t('Satu draf per analisis di browser ini. Hanya koreksi nada yang disimpan.','One draft per analysis in this browser. Only note edits are saved.')}</small>}
  </div>
}
