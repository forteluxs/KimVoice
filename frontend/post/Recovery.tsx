import type {Translate} from '../model'
import {initial} from './model'
import type {useHistory} from './history'

type Props={h:ReturnType<typeof useHistory>,t:Translate,reset:(action:()=>void)=>void}

function download(raw:string){
  const url=URL.createObjectURL(new Blob([raw],{type:'application/json'}))
  const link=document.createElement('a')
  link.href=url;link.download='KimVoice-draft.json';link.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}

export function Recovery({h,t,reset}:Props){
  if(h.conflict)return <div className="jpBox" role="alert">
    <strong>{t('Draf berubah di tab lain. Simpan otomatis dijeda.','Another tab changed the draft. Autosave paused.')}</strong>
    <p>{t('Simpan versi tab ini sebelum membuka draf terbaru.','Save this tab as a version before opening the latest draft.')}</p>
    <div className="row">
      <button onClick={h.snapshot}>{t('Simpan versi tab ini','Save this tab as a version')}</button>
      <button onClick={()=>download(JSON.stringify(h.draft))}>{t('Unduh draf tab ini','Download this draft')}</button>
      <button onClick={()=>reset(h.reload)}>{t('Buka draf terbaru','Open latest draft')}</button>
    </div>
  </div>
  if(h.damaged)return <div className="jpBox" role="alert">
    <strong>{t('Draf tidak lengkap atau rusak.','This draft is incomplete or damaged.')}</strong>
    <p>{t('Salinan asli akan dicadangkan sebelum pemulihan.','The original will be backed up before recovery.')}</p>
    <div className="row">
      <button onClick={()=>download(h.raw??'')}>{t('Unduh salinan asli','Download original')}</button>
      {h.versions.length>0&&<select aria-label={t('Pulihkan versi','Restore version')} value=""
        onChange={e=>reset(()=>h.recover(h.versions[+e.target.value].draft))}>
        <option disabled value="">{t('Pulihkan versi','Restore version')}</option>
        {h.versions.map((v,i)=><option value={i} key={v.id??i}>{v.draft.mix.title} · {v.date}</option>)}
      </select>}
      <button onClick={()=>reset(()=>h.recover(initial))}>{t('Mulai proyek baru','Start a new project')}</button>
    </div>
  </div>
  return null
}
