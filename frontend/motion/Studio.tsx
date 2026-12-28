import {lrc} from './karaoke'
import {useState,useMemo,useRef,useEffect} from 'react'
import type {Job,Translate} from '../model'
import {musicHistory} from '../post/music'
import {storyboard,move,sizes,type Design,type Style,type Ratio} from './story'
import {Preview,fonts,useUrl} from './Preview'
import {image,load} from './source'
import '@fontsource/bangers/latin-400.css'
import '@fontsource/barlow-condensed/latin-800.css'
import './studio.css'

const initial={brand:'Mendoan Kane',color:'#fa442b',style:'ad',ratio:'9:16',mascot:true,captions:false} satisfies Design
const demo={duration:15,score:{wave:[],period:.56,offset:0}}
export default function Studio({jobs,t}:{jobs:Job[],t:Translate}){
  const songs=musicHistory(jobs,false)
  const [source,setSource]=useState<Awaited<ReturnType<typeof load>>>()
  const [design,setDesign]=useState<Design>(initial)
  const [cues,setCues]=useState([{start:0,text:initial.brand}])
  const [script,write]=useState('')
  const [song,setSong]=useState(''),[error,warn]=useState(''),[loading,busy]=useState(false)
  const [progress,report]=useState<number>(),[output,result]=useState<Blob>()
  const player=useRef<HTMLAudioElement>(null),task=useRef<AbortController|null>(null)
  const {score,duration}=source??demo
  const url=useUrl(output)
  const film=useMemo(()=>({...design,brand:design.brand.trim()||'KimVoice',cues,duration,score}),[design,cues,score,duration])
  function patch(p:Partial<Design>){setDesign(d=>({...d,...p}));result(undefined)}
  function change(next:typeof cues){setCues(next);result(undefined)}
  async function open(input:File|string,take?:string){
    warn('');busy(true)
    try{
      const data=await load(input,take)
      const brand=data.brand|| (input instanceof File?input.name.replace(/\.[^.]+$/,''):'KimVoice')
      player.current?.pause()
      write(data.lyrics)
      setSource(data);setSong(typeof input==='string'?input:'')
      patch({brand,mascot:/mendoan/i.test(brand)})
      change(storyboard(data.lyrics,brand,data.duration,data.score))
    }catch{
      warn(t('Gagal membuka audio. Coba WAV atau MP3 mono/stereo 0,5–60 detik, maks. 32 MB.','Cannot open audio. Try a mono/stereo WAV or MP3, 0.5–60 seconds, up to 32 MB.'))
    }finally{busy(false)}
  }
  useEffect(()=>{
    const stored=sessionStorage.getItem('motion.take')
    if(stored){
      sessionStorage.removeItem('motion.take')
      const {job,take}=JSON.parse(stored)
      if(job)void open(job,take)
    }
    return ()=>task.current?.abort()
  },[])
  async function exportVideo(){
    if(!source)return
    const controller=new AbortController()
    task.current=controller
    player.current?.pause();report(0);warn('');result(undefined)
    try{
      const {encode}=await import('./export')
      await fonts()
      const blob=await encode(film,source.audio,controller.signal,report)
      if(!controller.signal.aborted)result(blob)
    }catch{
      if(!controller.signal.aborted)warn(t('Ekspor gagal. Gunakan Chrome lokal dengan encoder H.264 dan coba lagi.','Export failed. Use local Chrome with H.264 encoding and retry.'))
    }finally{report(undefined);task.current=null}
  }
  const styles: [Style,string][]=[['ad',t('Iklan','Ad')],['comic','Motion comic'],['lyrics',t('Lirik','Lyrics')],['explain','Explainer']]
  return <section className="mv">
    <div className="mvBar"><h1>Motion Studio</h1>
      <div className="row">
      {url&&<a download={film.brand+'.mp4'} href={url}>{t('Unduh','Download')} MP4 ↓</a>}
      {progress===undefined?<button className="primary" disabled={!source||loading} onClick={exportVideo}>{t('Ekspor','Export')} MP4 ↗</button>:
        <button onClick={()=>task.current?.abort()}>{progress}% · {t('Batalkan','Cancel')}</button>}
      </div>
    </div>
    {error&&<p role="alert">{error}</p>}
    {progress!==undefined&&<progress value={progress} max={100}/>}
    <div className="mvGrid">
      <fieldset disabled={loading||progress!==undefined}>
        <h2>01 · Audio</h2>
        <select aria-label="Jingle Studio" value={song} onChange={e=>void open(e.target.value)}>
          <option value="" disabled>Jingle Studio · {t('Pilih hasil','Select track')}</option>
          {songs.map(s=><option key={s.id} value={s.id}>{s.title} · {s.id.slice(0,6)}</option>)}
        </select>
        <label>{t('Atau buka audio lokal','Or open local audio')} · 0.5–60 s
          <input type="file" accept="audio/*" onChange={e=>{const f=e.target.files?.[0];if(f)void open(f);e.target.value=''}}/></label>
        {loading&&<progress/>}
        <h2>02 · {t('Gaya visual','Art direction')}</h2>
        <div className="mvStyles">{styles.map(([key,label])=><button key={key} aria-pressed={design.style===key} onClick={()=>patch({style:key})}>{label}</button>)}</div>
        <div className="mvBar">{Object.keys(sizes).map(r=><button key={r} aria-pressed={design.ratio===r} onClick={()=>patch({ratio:r as Ratio})}>{r}</button>)}</div>
        <div className="mvBrand">
        <label>{t('Merek','Brand')}<input maxLength={42} value={design.brand} onChange={e=>patch({brand:e.target.value})}/></label>
        <label>{t('Warna','Color')}<input type="color" value={design.color} onChange={e=>patch({color:e.target.value})}/></label>
        </div>
        <label>Logo · PNG / JPG / WebP
        <input type="file" accept="image/png,image/jpeg,image/webp" onChange={async e=>{
          const f=e.target.files?.[0];e.target.value=''
          if(!f)return
          busy(true);warn('')
          try{patch({logo:await image(f)})}catch{warn(t('Pilih gambar valid hingga 5 MB, 16 MP.','Choose a valid image up to 5 MB, 16 MP.'))}finally{busy(false)}
        }}/></label>
        {design.logo?<button onClick={()=>patch({logo:undefined})}>{t('Lepas logo','Remove logo')}</button>:
        <label className="check"><input type="checkbox" checked={design.mascot} onChange={e=>patch({mascot:e.target.checked})}/>{t('Maskot mendoan','Mendoan mascot')}</label>}
        <label className="check"><input type="checkbox" checked={!!design.karaoke} onChange={e=>patch({karaoke:e.target.checked})}/>Karaoke · {t('Sorot per baris','Line highlighting')}</label>
        <label className="check"><input type="checkbox" disabled={design.karaoke} checked={design.captions||!!design.karaoke} onChange={e=>patch({captions:e.target.checked})}/>Subtitle</label>
      </fieldset>
      <Preview player={player} file={source?.file} film={film} t={t}/>
      <fieldset disabled={!source||loading||progress!==undefined}>
        <div className="mvBar"><h2>03 · Storyboard</h2>{source&&<small>≈ {Math.round(60/score.period)} BPM</small>}</div>
        <small>{t('Estimasi per baris. Sesuaikan detik mulai dengan vokal.','Estimated per line. Adjust start times to the vocals.')}</small>
        {source&&<a href={'data:text/plain;charset=utf-8,'+encodeURIComponent(lrc(cues))} download={film.brand+'.lrc'}>{t('Unduh lirik','Download lyrics')} · LRC ↓</a>}
        <details>
          <summary>{t('Tempel lirik','Paste lyrics')}</summary>
          <textarea rows={5} maxLength={5000} aria-label={t('Naskah','Script')} placeholder={t('Satu adegan per baris','One scene per line')} value={script} onChange={e=>write(e.target.value)}/>
          <button disabled={!script.trim()} onClick={()=>change(storyboard(script,film.brand,duration,score))}>{t('Ganti semua adegan','Replace all scenes')}</button>
        </details>
        <button onClick={()=>change(storyboard(cues.map(c=>c.text).join('\n'),film.brand,duration,score))}>{t('Atur ulang mengikuti beat','Rebuild on beat')}</button>
        <div className="mvList">{cues.map((cue,i)=><div key={i}>
          <div className="mvBar">
            <button title={t('Lompat','Seek')} onClick={()=>player.current!.currentTime=cue.start}>▶ {i+1}</button>
            <input aria-label={t('Mulai','Start')+' '+(i+1)} type="number" step=".01" disabled={!i} key={cue.start} defaultValue={+cue.start.toFixed(2)}
              onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}}
              onBlur={e=>{
                const next=move(cues,i,e.target.valueAsNumber,duration)
                e.target.value=next[i].start.toFixed(2)
                if(next[i].start!==cue.start)change(next)
              }}/> s
            <button aria-label={t('Hapus','Delete')+' '+(i+1)} disabled={cues.length===1} onClick={()=>change(cues.filter((_,j)=>i!==j).map((c,k)=>k?c:{...c,start:0}))}>×</button>
          </div>
          <textarea aria-label={t('Adegan','Scene')+' '+(i+1)} rows={2} value={cue.text} onChange={e=>change(cues.map((c,j)=>j===i?{...c,text:e.target.value}:c))}/>
        </div>)}</div>
        <button disabled={duration-cues.at(-1)!.start<.41} onClick={()=>change([...cues,{text:film.brand,start:(duration+cues.at(-1)!.start)/2}])}>＋ {t('Adegan','Scene')}</button>
      </fieldset>
    </div>
  </section>
}
