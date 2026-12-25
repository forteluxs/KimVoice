import {useEffect,useState} from 'react'
import {api,media} from './api'
import type {Render,Translate} from './model'

type Asset={archived?:boolean,id:string,name:string,duration:number}
type Layer={asset:string,kind:'music'|'effect',start:number,length:number,fade_in:number,fade_out:number,gain:number,loop:boolean}
export type Settings={voice_gain:number,duck:number,layers:Layer[]}
export type Check={index:number,flags:string[],heard:string|null,pitch:number|null,peak:number,baseline?:number|null,retries?:number,replaced?:boolean}
const flags:Record<string,[string,string]>={
  silence:['Hening','Silence'],peak:['Potensi clipping','Possible clipping'],drift:['Nada berbeda','Pitch drift'],
  truncated:['Akhir kata mungkin terpotong','Possible clipped word ending'],
  missing:['Kata hilang','Omission'],repeat:['Pengulangan','Repetition'],extra:['Kata ekstra','Extra words'],mismatch:['Kata berbeda','Mismatch']
}
export function Review({record,t,jump}:{record:Render,t:Translate,jump:(i:number)=>void}){
  const checks=record.result.checks
  if(!checks)return null
  return <details><summary>{t('Pemeriksaan VO','VO review')} · {checks.filter(c=>c.flags.length).length}/{checks.length} {t('perlu dicek','flagged')}</summary>
    <small>{t('Indikasi otomatis. Dengarkan untuk memastikan.','Automatic estimates. Listen to verify.')}</small>
    {checks.map((c,i)=><div key={c.index} className="row">
      <button onClick={()=>jump(i)}>#{c.index+1} · {c.pitch??'–'} Hz · {c.peak.toFixed(2)} peak</button>
      <span>{c.flags.map(f=>flags[f]?t(...flags[f]):f).join(', ')||'✓'}</span>
      {c.baseline!=null&&<small>{t('Acuan','Baseline')} {c.baseline.toFixed(1)} Hz</small>}
      {c.retries!=null&&<small>{t('Ulang','Retries')} × {c.retries}</small>}
      {c.replaced!==undefined&&<small>{c.replaced?t('Take baru','New take'):t('Take awal dipertahankan','Original retained')}</small>}
      {c.heard&&<small>Whisper · {c.heard}</small>}
    </div>)}
  </details>
}

export function Master({record,t,submit,busy,at}:{record:Render,t:Translate,submit:(r:Promise<string>)=>void,busy:boolean,at:number}){
  const {duration,timeline}=record.result
  const [assets,setAssets]=useState<Asset[]>([])
  const [settings,set]=useState<Settings>(record.payload.master??{voice_gain:0,duck:12,layers:[]})
  const [selected,select]=useState('')
  const [loading,load]=useState(false)
  const [error,fail]=useState('')
  const {layers}=settings
  useEffect(()=>{let live=true
    api<Asset[]>('assets').then(rows=>{if(live)setAssets(rows)}).catch(e=>fail(String(e)))
    return ()=>{live=false}
  },[])
  const asset=assets.find(x=>x.id===selected)
  const patch=(i:number,change:Partial<Layer>)=>set({...settings,layers:layers.map((x,n)=>n===i?{...x,...change}:x)})
  function add(kind:Layer['kind']){
    if(!asset)return
    const music=kind==='music',start=music?0:at,length=music?duration:Math.min(duration-start,asset.duration)
    const fade=music?Math.min(800,Math.floor(length/2)):0
    set({...settings,layers:[...layers,{asset:asset.id,kind,start,length,fade_in:fade,fade_out:fade,gain:music?-16:-8,loop:music}]})
  }
  async function upload(file:File){
    const data=new FormData()
    data.append('file',file)
    load(true);fail('')
    try{
      const row=await api<Asset>('assets',data)
      setAssets(prev=>[row,...prev]);select(row.id)
    }catch(e){fail(String(e))}finally{load(false)}
  }
  const invalid=layers.some(x=>x.start+x.length>duration||x.fade_in+x.fade_out>x.length||(!x.loop&&x.length>(assets.find(a=>a.id===x.asset)?.duration??0)))
  return <details className="masterbox" open={!!record.payload.master}>
    <summary>{t('Studio multitrack','Multitrack studio')} · {layers.length}/16</summary>
    <p>{t('Pilih segmen di atas untuk posisi efek. Master selalu memakai VO asli.','Select a segment above to place an effect. Masters always use the original VO.')}</p>
    <div className="row">
      <label>{t('Unggah audio','Upload audio')}<input type="file" accept="audio/*" disabled={loading} onChange={e=>{
        const file=e.target.files?.[0];if(file)void upload(file);e.target.value=''
      }}/></label>
      <select aria-label={t('Pustaka audio','Audio library')} value={selected} onChange={e=>select(e.target.value)}>
        <option value="">{t('Pilih audio','Select audio')}</option>
        {assets.filter(a=>!a.archived).map(a=><option key={a.id} value={a.id}>{a.name} · {a.duration/1000}s</option>)}
      </select>
      {asset&&<audio controls preload="none" src={media(asset.id)}/>}
      <button disabled={!asset||layers.length>=16} onClick={()=>add('music')}>＋ {t('Musik','Music')}</button>
      <button disabled={!asset||layers.length>=16} onClick={()=>add('effect')}>＋ SFX · {at/1000}s</button>
    </div>
    {error&&<p role="alert">{error}</p>}
    <form onSubmit={e=>{e.preventDefault();submit(api('jobs/'+record.id+'/master',settings))}}>
      <div className="row">
        <label>VO · {settings.voice_gain} dB<input type="range" min="-24" max="6" value={settings.voice_gain} onChange={e=>set({...settings,voice_gain:+e.target.value})}/></label>
        <label>{t('Redam musik saat bicara','Music ducking')} · {settings.duck} dB<input type="range" min="0" max="30" value={settings.duck} onChange={e=>set({...settings,duck:+e.target.value})}/></label>
      </div>
      <div className="lane">{timeline.map(c=><i key={c.index} style={{left:c.start/duration*100+'%',width:(c.end-c.start)/duration*100+'%'}}/>)}</div>
      {layers.map((x,i)=><div className="layer" key={i}>
        <div className={'lane '+x.kind}><i style={{left:x.start/duration*100+'%',width:x.length/duration*100+'%'}}/></div>
        <div className="row">
          <strong>{x.kind==='music'?t('Musik','Music'):'SFX'} · {assets.find(a=>a.id===x.asset)?.name}</strong>
          <label className="check"><input type="checkbox" checked={x.loop} onChange={e=>patch(i,{loop:e.target.checked})}/>{t('Ulang','Loop')}</label>
          <button type="button" onClick={()=>set({...settings,layers:layers.filter((_,n)=>n!==i)})}>{t('Lepas','Remove')}</button>
        </div>
        <div className="layer-fields">
          {(['start','length','fade_in','fade_out','gain'] as const).map((k,j)=><label key={k}>
            {[t('Mulai','Start'),t('Durasi','Length'),'Fade in','Fade out','Gain'][j]} · {j===4?'dB':'ms'}
            <input type="number" required min={j===4?-60:j===1?1:0} max={j===4?6:duration} value={x[k]} onChange={e=>patch(i,{[k]:+e.target.value})}/>
          </label>)}
        </div>
      </div>)}
      {invalid&&<p role="alert">{t('Periksa durasi sumber, posisi dan fade. Aktifkan ulang bila perlu.','Check clip length, position and fades. Enable loop if needed.')}</p>}
      <button className="primary" disabled={busy||loading||invalid||!layers.length}>{t('Buat master baru','Create new master')}</button>
    </form>
  </details>
}
