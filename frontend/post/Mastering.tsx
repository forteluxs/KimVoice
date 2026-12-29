import type {Translate} from '../model'
import type {Mix,Asset} from './model'

export type MasterInfo={
  preset:string,tone:number[],reduction:number[],width:number,limiter:number,
  reference:null|{lufs:number,crest:number,width:number,tone:number[]}
}

type Props={mix:Mix,assets:Asset[],presets:string[],change:(patch:Partial<Mix>)=>void,t:Translate}
export function Mastering({mix,assets,presets,change,t}:Props){
  const settings=mix.mastering
  const refs=assets.filter(a=>a.duration>=1000)
  const id=settings?.reference
  return <div className="jpBox">
    <div className="row">
      <strong>Mastering</strong>
      <label>Preset<select value={settings?.preset??''} onChange={e=>{
        const preset=e.target.value
        change({mastering:preset?{preset,reference:id}:null})
      }}>
        <option value="">{t('Standar','Standard')}</option>
        {presets.map(name=><option key={name}>{name}</option>)}
      </select></label>
      <label className="grow">{t('Audio referensi','Reference audio')}
        <select value={id??''} onChange={e=>change({mastering:{preset:settings?.preset??presets[0],reference:e.target.value||null}})}>
          <option value="">{t('Tanpa referensi','No reference')}</option>
          {id&&!refs.some(a=>a.id===id)&&<option disabled value={id}>{t('Aset hilang','Missing asset')}</option>}
          {refs.map(a=><option key={a.id} value={a.id}>{a.name} · {(a.duration/1000).toFixed(1)} s</option>)}
        </select>
      </label>
    </div>
    <small>{settings
      ?t('EQ dinamis · Kompresi 3 band · Proteksi transien · Stereo · Limiter 4×','Dynamic EQ · 3-band compression · Transient protection · Stereo · 4× limiter')
      :t('Ekspor standar memakai gain statis. Mix Assist memakai Natural.','Standard export uses static gain. Mix Assist uses Natural.')}</small>
    <small>{t('Pakai Impor stereo di atas untuk menambah referensi. Analisis memakai 60 detik pertama. Target LUFS tetap milik proyek.',
      'Use Import stereo above to add a reference. Analysis uses the first 60 seconds. The project sets the LUFS target.')}</small>
  </div>
}

export function MasterReadout({info,t}:{info:MasterInfo,t:Translate}){
  const ref=info.reference
  return <div>
    <div className="row"><strong>{info.preset}</strong>
      <span>EQ · {info.tone.join(' / ')} dB</span>
      <span>{t('Reduksi maksimum','Max reduction')} · {info.reduction.join(' / ')} dB</span>
      <span>Side ×{info.width} · Limiter 4× · −{info.limiter} dB</span>
    </div>
    {ref&&<small>{t('Referensi','Reference')} · {ref.lufs} LUFS · Crest {ref.crest} dB · Side {ref.width} dB</small>}
  </div>
}
