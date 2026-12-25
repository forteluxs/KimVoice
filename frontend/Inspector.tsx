import {useState} from 'react'
import type {Translate} from './model'

type Marker={kind:'clip'|'click'|'crackle'|'hiss',start:number,end:number,fixable:boolean}
export type Inspection={markers:Marker[],peaks:number[],rate:number,frames:number,count:number}
export type Repair={changed:number,starts:number[],rate:number}
type Props={report:Inspection,t:Translate,busy:boolean,play:(start:number,end:number)=>void,repair:(starts:number[])=>void}

export function Inspector({report,t,busy,play,repair}:Props){
  const {frames,markers,peaks,rate,count}=report
  const eligible=markers.filter(m=>m.fixable).map(m=>m.start)
  const [selected,set]=useState(eligible)
  const [focus,choose]=useState<number>()
  const label={click:t('Klik','Click'),crackle:t('Kresek','Crackle'),clip:'Clipping',hiss:t('Desis','Hiss')}
  function listen(m:Marker){
    choose(m.start)
    play(m.start/rate,m.end/rate)
  }
  return <div className="inspection">
    <strong>Voice Inspector · {count} {t('indikasi','flags')}</strong>
    <svg role="img" aria-label={t('Gelombang dan lokasi indikasi','Waveform and flagged positions')} viewBox="0 0 1000 100" preserveAspectRatio="none">
      <path stroke="currentColor" strokeWidth={Math.max(.65,800/peaks.length)}
        d={peaks.map((v,i)=>'M'+i*1000/peaks.length+' '+(50-v*49)+'v'+(98*v)).join('')}/>
      {markers.map((m,i)=><path key={i} stroke={m.start===focus?'var(--ink)':'var(--hot)'} strokeWidth="3" d={'M'+m.start*1000/frames+' 0v100'}/>)}
    </svg>
    <small>{count?t('Putar untuk memeriksa. Konsonan alami bisa ikut ditandai. Hanya klik dan kresek terpilih yang diproses.','Listen first. Natural consonants can be flagged. Only selected clicks and crackle will be processed.'):t('Tidak ada indikasi di atas ambang.','No flags above the thresholds.')}</small>
    {count>markers.length&&<small>{t('Ditampilkan','Showing')} {markers.length} / {count}</small>}
    <div className="findings">{markers.map((m,i)=>{
      const time=(m.start/rate).toFixed(3)+' s'
      return <div key={i} className="row">
        <button className={m.start===focus?'active':''} onClick={()=>listen(m)}>▶ {time}</button>
        <label className="check">{m.fixable&&<input type="checkbox" aria-label={label[m.kind]+' '+time}
          checked={selected.includes(m.start)} onChange={e=>set(e.target.checked?[...selected,m.start]:selected.filter(x=>x!==m.start))}/>}
          {label[m.kind]}{!m.fixable&&' · '+t('Cek manual','Review only')}</label>
      </div>
    })}</div>
    {!!eligible.length&&<button className="primary" disabled={busy||!selected.length} onClick={()=>repair(selected)}>
      Auto Repair · {selected.length} · {t('Simpan salinan','Save copy')}</button>}
  </div>
}

export function RepairPreview({info,t,original,switchTo,play}:{
  info:Repair,t:Translate,original:boolean,switchTo:(before:boolean)=>void,play:(start:number,end:number)=>void
}){
  return <div className="inspection">
    <strong>Auto Repair · {info.changed} {t('sampel diubah','samples changed')}</strong>
    <div className="row">{[true,false].map(before=><button key={String(before)} className={original===before?'active':''}
      aria-pressed={original===before} onClick={()=>switchTo(before)}>{before?t('A · Asli','A · Original'):t('B · Hasil','B · Result')}</button>)}</div>
    <div className="findings row">{info.starts.map(start=><button key={start} onClick={()=>play(start/info.rate,start/info.rate)}>▶ {(start/info.rate).toFixed(3)} s</button>)}</div>
  </div>
}
