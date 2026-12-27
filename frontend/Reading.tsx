import {SpeechLanguages} from './SpeechLanguages'
import {useEffect,useRef,useState} from 'react'
import {styleName} from './CloneStudio'
import {toneLabel} from './dialogue'
import {api,media} from './api'
import type {Project,Scene,Translate} from './model'

type Preview={reference?:{id:string,language:string,style:string}|null,tone:string,intent:string,text:string,speed:number,gap:number,takes:{file:string,take:string|null}[]}
type Props={project:Project,index:number,change:(data:Partial<Scene>)=>void,t:Translate,
  submit:(request:Promise<string>)=>void,refreshKey:string,busy:boolean}

export function Reading({project,index,change,t,submit,refreshKey,busy}:Props){
  const s=project.scenes[index]
  const [preview,setPreview]=useState<Preview>()
  const [error,setError]=useState('')
  const [count,setCount]=useState(2)
  const [active,setActive]=useState('')
  const [manual,setManual]=useState(s.reading!=null)
  useEffect(()=>setManual(false),[s.text])
  const spelling=useRef<HTMLTextAreaElement>(null)
  function vowel(letter:string){
    const field=spelling.current!
    if(field.value.length>=field.maxLength&&field.selectionStart===field.selectionEnd)return
    field.setRangeText(letter,field.selectionStart,field.selectionEnd,'end')
    field.focus()
    change({reading:field.value,take:null})
  }
  const player=useRef<HTMLAudioElement>(null)
  const request=JSON.stringify({project:{...project,scenes:project.scenes.slice(index,index+2).filter(x=>x.text.trim())},only:0})
  useEffect(()=>{
    let live=true
    setPreview(undefined)
    setError('')
    if(!s.text.trim())return
    const timer=setTimeout(()=>{
      api<Preview>('preview',JSON.parse(request)).then(result=>{if(live)setPreview(result)})
        .catch(e=>{if(live)setError(e.message)})
    },250)
    return ()=>{live=false;clearTimeout(timer)}
  },[request,refreshKey])
  function audition(file:string){
    const audio=player.current!
    if(file===active&&!audio.paused){audio.pause();return}
    audio.src=media(file)
    setActive(file)
    void audio.play()
  }
  return <div className="reading">
    <div className="row spread"><strong>{t('Teks yang dibaca','Spoken text')}</strong>
      {preview&&<small>{preview.speed}× · {t('Jeda','Pause')} {preview.gap} ms</small>}</div>
    {(project.provider??'omnivoice')==='omnivoice'&&<label>{t('Bahasa segmen','Segment language')}
      <select value={s.language??''} onChange={e=>change({language:e.target.value||null,take:null})}>
        <option value="">{t('Ikuti proyek','Use project language')} · {project.language.toUpperCase()}</option>
        <SpeechLanguages arabic t={t}/>
      </select>
    </label>}
    {preview?.reference&&<details><summary>{t('Referensi terpilih','Selected reference')} · {preview.reference.language.toUpperCase()} · {styleName(preview.reference.style,t)}</summary>
      <audio controls preload="none" src={media(preview.reference.id)}/></details>}
    {s.tone==='auto'&&preview&&<small>{t('Ekspresi','Expression')} · {toneLabel(preview.tone,t)}</small>}
    {project.natural&&s.tone==='neutral'&&preview&&<small>{t('Nuansa','Tone')} · {t(({question:'Pertanyaan',reflective:'Renungan',upbeat:'Ceria',emphasis:'Penegasan',neutral:'Netral'} as Record<string,string>)[preview.intent],preview.intent)}</small>}
    {error?<p role="alert">{error}</p>:<p dir="auto">{preview?.text||t('Isi naskah untuk melihat cara baca.','Enter text to preview the reading.')}</p>}
    {manual||s.reading!=null?
      <><textarea dir="auto" ref={spelling} aria-label={t('Cara baca','Reading')} rows={3} value={s.reading??''} maxLength={2000}
        onChange={e=>change({reading:e.target.value||null,take:null})}/>
        <div className="row vowels">
          {['e','é','è','ê'].map(v=><button key={v} onClick={()=>vowel(v)}>{v}</button>)}
          <small>{t('Pilih huruf yang ingin diganti.','Select a letter to replace.')}</small>
        </div>
        <small>{t('Ejaan manual menggantikan kamus hanya di segmen ini.','Manual spelling overrides the dictionary for this segment.')}</small>
        <button onClick={()=>{setManual(false);change({reading:null,take:null})}}>{t('Kembali ke otomatis','Reset reading')}</button></>:
      <button disabled={!preview} onClick={()=>{setManual(true);change({reading:preview!.text.replace(/^\[(sigh|laughter)\] /,'')})}}>
        {t('Koreksi cara baca','Edit pronunciation')}</button>}
    {project.provider!=='laras'&&<><div className="row spread takeHead"><strong>{t('Bandingkan take','Compare takes')}</strong>
      <div className="row"><select aria-label={t('Jumlah take','Take count')} value={count} onChange={e=>setCount(+e.target.value)}>
        {[2,3,4].map(n=><option key={n}>{n}</option>)}</select>
        <button disabled={busy||!preview} onClick={()=>submit(api('takes',{project,only:index,count}))}>＋ {t('Buat','Generate')}</button></div>
    </div>
    <small>{t('Audio asli sebelum mixing. Pilihan dipakai saat ekspor.','Raw audio before mixing. Your choice is used for export.')}</small>
    <audio ref={player} onPause={()=>setActive('')} onPlay={e=>setActive(e.currentTarget.src.split('/').pop()!.split('.')[0])} onEnded={()=>setActive('')}/>
    {preview?.takes.map(({file,take},i)=><div className="row take" key={file}>
      <button type="button" className="grow" onClick={()=>audition(file)}>{active===file?'Ⅱ':'▶'} Take {i+1}</button>
      <button aria-pressed={s.take===take} className={s.take===take?'active':''} onClick={()=>change({take})}>
        {s.take===take?t('✓ Dipilih','✓ Selected'):t('Pilih','Select')}</button></div>)}
    </>}
  </div>
}
