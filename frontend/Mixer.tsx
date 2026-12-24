import {useReducer} from 'react'
import {api} from './api'
import {clean,history,invalid,levels,type Levels} from './mix'
import type {Render,Translate} from './model'

type Props={record:Render,selected:number,t:Translate,busy:boolean,submit:(request:Promise<string>)=>void}
export function Mixer({record,selected,t,busy,submit}:Props){
  const [{present,past,future},dispatch]=useReducer(history,clean)
  const {timeline}=record.result
  const track=timeline[selected]
  const index=track.index
  const original=levels(record.payload.project.scenes[index])
  const x=present[index]??original
  const change=(patch:Partial<Levels>)=>dispatch({index,original,next:{...x,...patch}})
  const edits=Object.entries(present).map(([i,v])=>({index:+i,...v}))
  const error=timeline.find(item=>present[item.index]&&invalid(item,present[item.index]))
  const remaining=(track.raw_ms??0)-x.trim_start-x.trim_end
  return <section className="mixbox">
    <div className="row mixHeader">
      <strong>{t('Segmen','Segment')} {index+1}</strong>
      <small className="grow">{t('Sisa klip mentah','Raw audio left')} · {(remaining/1000).toFixed(3)} s</small>
      <button disabled={!past.length} onClick={()=>dispatch('undo')}>↶ {t('Urung','Undo')}</button>
      <button disabled={!future.length} onClick={()=>dispatch('redo')}>↷ {t('Ulang','Redo')}</button>
      <button disabled={!edits.length} onClick={()=>dispatch('reset')}>{t('Reset semua','Reset all')}</button>
    </div>
    <div className="mixfields">
      {(['trim_start','trim_end'] as const).map(k=><label key={k}>{k==='trim_start'?t('Potong awal','Trim start'):t('Potong akhir','Trim end')} · ms
        <input type="number" min="0" max="15000" value={x[k]} onChange={e=>change({[k]:Number(e.target.value)})}/></label>)}
      <label>{t('Volume','Gain')} · dB<input type="number" min="-24" max="6" step=".5" value={x.gain} onChange={e=>change({gain:Number(e.target.value)})}/></label>
      <label>{t('Jeda','Pause')} · ms<input type="number" min="0" max="15000" placeholder="Auto" value={x.pause??''} onChange={e=>change({pause:e.target.value===''?null:Number(e.target.value)})}/></label>
    </div>
    <div className="row">
      {error?<small className="grow" role="alert">{t('Periksa nilai dan sisakan minimal 10 ms di segmen ','Check values and keep at least 10 ms in segment ')}{error.index+1}</small>:
        <small className="grow">{t('Pemutar masih memakai hasil awal. Buat versi baru untuk mendengar perubahan.','Playback uses the original audio. Create a new mix to hear changes.')}</small>}
      <button className="primary" disabled={busy||!!error||!edits.length}
        onClick={()=>submit(api('jobs/'+record.id+'/mix',{edits}))}>{t('Buat versi baru','Create new mix')} · {edits.length}</button>
    </div>
  </section>
}
