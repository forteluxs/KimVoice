import type {Translate} from '../model'
import type {Mix} from './model'
import type {Report} from './Master'

export type AdviceReport=Report & {
  before:Report, suggested:Mix, ai:boolean,
  balance:null|{gap:number,target:number,actual?:number|null},
  observations:{index:number,rms:number,peak:number,crest:number,labels:string[],speech:boolean}[]
}

export function Advice({report,original,apply,t}:{report:AdviceReport,original:Mix,apply:()=>void,t:Translate}){
  const {balance,suggested,observations}=report
  return <div className="jpBox">
    <div className="row"><strong>Mix Assist · {report.ai?'YAMNet + DSP':t('Pengukuran audio','Audio measurements')}</strong>
      {balance?<span>{t('Vokal relatif ke musik','Lead vs music')} · {balance.gap} dB → {balance.actual!=null&&<strong>{balance.actual} dB · </strong>}target {balance.target} dB</span>
        :<span>{t('Vokal dan musik kurang bertumpuk untuk menyesuaikan gain','Insufficient lead and music overlap to adjust gain')}</span>}</div>
    {observations.map(({index,rms,peak,crest,labels,speech})=>{
      const a=original.tracks[index],b=suggested.tracks[index],changes=[]
      if(a.gain!==b.gain)changes.push('Gain '+a.gain+' → '+b.gain+' dB')
      if(b.eq?.some((v,i)=>v!==(a.eq?.[i]??0)))changes.push('EQ '+b.eq.join(' / ')+' dB')
      if(!a.compress&&b.compress)changes.push(t('Kompresi','Compression'))
      return <div className="row" key={index}>
        <strong>{index+1} · {a.role.toUpperCase()}</strong>
        {labels.length>0&&<small>YAMNet · {labels.includes('Speech')===labels.includes('Singing')?t('ikuti peran trek','using track role'):speech?t('ucapan','speech'):t('nyanyian','singing')}</small>}
        <small>{rms} dB RMS · {peak} dBFS · Crest {crest} dB</small>
        <span>{changes.join(' · ')||t('Tetap','Unchanged')}</span>
      </div>
    })}
    <div className="row"><button onClick={apply}>{t('Muat saran B','Load suggestion B')}</button>
      <small>{t('Mengganti draf mixer. Gunakan Urungkan untuk kembali. Unduhan di bawah untuk B.','Replaces the mixer draft. Undo restores it. Downloads below are for B.')}</small></div>
  </div>
}
