import {SpeechLanguages} from './SpeechLanguages'
import {useState} from 'react'
import {readPresets,type Preset} from './presets'
import {Dialogue} from './Dialogue'
import {toneLabel} from './dialogue'
import tones from './tones.json'
import {Natural} from './Natural'
import {Reading} from './Reading'
import {Dictionary} from './Dictionary'
import {motion} from 'motion/react'
import {narrations,scene,split,type Project,type Scene,type Translate,type Voice} from './model'

type Props = {hasVox:boolean,hasLaras:boolean,submit:(request:Promise<string>)=>void,refreshKey:string,p:Project, patch:(change:Partial<Project>)=>void,voices:Voice[],t:Translate,
  generate:(p:Project,index?:number)=>void,save:()=>void,busy:boolean}
export function Editor({hasVox,hasLaras,submit,refreshKey,p,patch,voices,t,generate,save,busy}:Props){
  const [current,select]=useState(0)
  const [commas,setCommas]=useState(false)
  const [presets,setPresets]=useState<Record<string,Preset>>(()=>readPresets(localStorage.getItem('kimvoice.presets.v1')))
  const [speaker,setSpeaker]=useState('')
  const index=Math.min(current,p.scenes.length-1)
  const s=p.scenes[index]
  function change(i:number,v:Partial<Scene>){
    patch({scenes:p.scenes.map((x,n)=>i===n?{...x,...v}:x)})
  }
  function move(i:number,to:number){
    const scenes=[...p.scenes]
    scenes.splice(to,0,...scenes.splice(i,1))
    patch({scenes});select(to)
  }
  function regenerate(i:number){
    const take=crypto.randomUUID().replaceAll('-','')
    const scenes=p.scenes.map((x,n)=>n===i?{...x,take}:x)
    patch({scenes}); generate({...p,scenes},i)
  }
  const voiceOptions=<><option value="">{t('Suara otomatis','Auto voice')}</option>
    {voices.map(v=><option key={v.id} value={v.id} disabled={v.archived}>{v.favorite?'★ ':''}{v.name}{v.archived?t(' (arsip)',' (archived)'):''}</option>)}</>
  const pauseNames:Record<string,string>={comma:t('Koma','Comma'),period:t('Titik','Period'),
    question:t('Tanya','Question'),exclamation:t('Seru','Exclamation'),paragraph:t('Paragraf','Paragraph'),chapter:t('Bab','Chapter')}
  const fields={gain:t('Volume (dB)','Gain (dB)'),trim_start:t('Potong awal (ms)','Trim start (ms)'),trim_end:t('Potong akhir (ms)','Trim end (ms)')}
  const vox=p.provider==='voxcpm2'
  const needsOmni=p.language==='ar'||p.scenes.some(x=>!!x.language)
  const voxReady=hasVox&&!needsOmni&&p.scenes.every(x=>!['sigh','laugh'].includes(x.tone)&&!voices.find(v=>v.id===x.voice)?.adapter)
  busy=busy||(vox&&!voxReady)
  const laras=p.provider==='laras'
  const compatible=!needsOmni&&p.language==='id'&&p.scenes.every(x=>!x.voice&&!x.take&&x.tone==='neutral')
  const count=p.scenes.reduce((sum,x)=>sum+x.text.length,0)
  return <>
    <header><input className="title" aria-label={t('Judul','Title')} value={p.title} maxLength={150} onChange={e=>patch({title:e.target.value})}/>
      <button onClick={save}>{t('Simpan','Save')}</button>
      <button className="primary" disabled={busy} onClick={()=>generate(p)}>▶ {t('Buat semua','Generate all')}</button></header>
    <div className="workspace">
    <section>
      <div className="row spread"><h2>{t('Naskah','Script')}</h2><small>{p.scenes.length} {t('segmen','segments')} · {count} {t('karakter','characters')}</small></div>
      {!laras&&<Dialogue p={p} voices={voices} t={t} patch={patch} select={select}/>}
      <div className="row toolbar">
        <button onClick={()=>{const scenes=p.scenes.flatMap(x=>split(x,commas))
        if(scenes.length!==p.scenes.length){patch({scenes});select(0)}}}>{t('Pisah per kalimat','Split sentences')}</button>
        <label className="check"><input type="checkbox" checked={commas} onChange={e=>setCommas(e.target.checked)}/>{t('Termasuk koma','Include commas')}</label>
      </div>
      {p.scenes.map((x,i)=><motion.article initial={{opacity:0,y:6}} animate={{opacity:1,y:0}}
        key={i} className={i===index?'selected':''} onFocus={()=>select(i)} onClick={()=>select(i)}>
        <div className="row">
          <b className="number">{String(i+1).padStart(2,'0')}</b>
          {x.speaker&&<strong>{x.speaker}</strong>}
          <small>{toneLabel(x.tone,t)}</small>
          <select disabled={laras} aria-label={t('Pembicara','Speaker')} value={x.voice||''} onChange={e=>change(i,{voice:e.target.value||null,take:null})}>{voiceOptions}</select>
          <span className="grow"/>
          <button disabled={!i} aria-label={t('Naik','Up')} onClick={e=>{e.stopPropagation();move(i,i-1)}}>↑</button>
          <button disabled={i===p.scenes.length-1} aria-label={t('Turun','Down')} onClick={e=>{e.stopPropagation();move(i,i+1)}}>↓</button>
          <button aria-label={t('Hapus','Delete')} disabled={p.scenes.length===1} onClick={()=>patch({scenes:p.scenes.filter((_,n)=>n!==i)})}>×</button>
        </div>
        {x.reading&&<small>{t('Cara baca manual aktif. Mengedit naskah meresetnya.','Manual reading active. Editing text resets it.')}</small>}
        <textarea dir="auto" rows={Math.min(12,Math.max(3,Math.ceil(x.text.length/52)))} value={x.text}
          placeholder={t('Tempel naskah di sini, lalu pisah per kalimat…','Paste your script here, then split into sentences…')}
          onChange={e=>change(i,{text:e.target.value,reading:null,take:null})}/>
        {i===index&&<Reading key={i} project={p} index={i} t={t} submit={submit} busy={busy} refreshKey={refreshKey}
          change={v=>change(i,v)}/>}
        <div className="row">
          <button disabled={busy} onClick={()=>generate(p,i)}>▶ {t('Dengar','Preview')}</button>
          <button disabled={busy||laras} onClick={()=>regenerate(i)}>↻ {t('Buat ulang','Regenerate')}</button>
          <span className="grow"/>
          <label className="check">{t('Jeda','Pause')}<input className="short" type="number" min="0" max="15000" placeholder="Auto" value={x.pause??''}
            onChange={e=>change(i,{pause:e.target.value===''?null:+e.target.value})}/>ms</label>
        </div>
      </motion.article>)}
      <button className="add" onClick={()=>{select(p.scenes.length);patch({scenes:[...p.scenes,scene('',s.voice,s.chapter)]})}}>＋ {t('Tambah segmen','Add segment')}</button>
    </section>
    <aside className="panel">
      <h2>{t('Pengaturan suara','Voice settings')}</h2>
      <label>Model<select value={p.provider??'omnivoice'} onChange={e=>patch({provider:e.target.value as Project['provider']})}>
          <option value="omnivoice">OmniVoice</option>
          <option value="voxcpm2" disabled={!voxReady}>VoxCPM2 · CPU</option>
          <option value="laras" disabled={!compatible||!hasLaras}>Laras</option>
        </select></label>
        {needsOmni&&<small>{t('Bahasa Arab dan pilihan bahasa per segmen memerlukan OmniVoice.','Arabic and segment language overrides require OmniVoice.')}</small>}
        {!hasVox&&<small>VoxCPM2 · bash setup-voxcpm2.sh · {t('mulai ulang server','restart server')}</small>}
        {hasVox&&!voxReady&&<small>{t('VoxCPM2 memerlukan profil tanpa LoRA dan ekspresi selain tawa atau helaan napas.','VoxCPM2 requires non-LoRA profiles without laugh or sigh effects.')}</small>}
        {vox&&<small>{t('Maksimal 300 karakter per segmen. Bahasa dideteksi otomatis.','Up to 300 characters per segment. Automatic language detection.')}</small>}
        {laras&&!hasLaras?<p role="alert">{t('Laras dinonaktifkan. Pilih OmniVoice.','Laras disabled. Select OmniVoice.')}</p>:
          (laras||(!vox&&!compatible&&hasLaras))&&<p>{t('Laras memakai bahasa Indonesia, suara otomatis dan ekspresi netral tanpa pilihan take.','Laras requires Indonesian, auto voice, neutral expression and no selected takes.')}</p>}
      <Natural p={p} patch={patch} t={t}/>
      <label>{t('Gaya narasi','Narration style')}
        <select value={p.narration??'original'} onChange={e=>patch({narration:e.target.value as Project['narration']})}>
          {Object.entries(narrations).map(([id,[local,en]])=><option key={id} value={id}>{t(local,en)}</option>)}
        </select>
      </label>
      <p>{t('Pisah per kalimat untuk mengatur irama di akhir segmen. Centang Termasuk koma untuk jeda di tengah kalimat. Klik Dengar untuk mencoba gaya.','Split sentences to shape each ending. Select Include commas for mid-sentence pauses. Use Preview to hear the style.')}</p>
      <label>{t('Pembicara untuk semua segmen','Speaker for all segments')}
        <select disabled={laras} value={speaker} onChange={e=>setSpeaker(e.target.value)}>{voiceOptions}</select></label>
      <button disabled={laras} onClick={()=>patch({scenes:p.scenes.map(x=>({...x,voice:speaker||null,take:x.voice===(speaker||null)?x.take:null}))})}>{t('Terapkan ke semua','Apply to all')}</button>
      <div className="pair">
        <label>{t('Bahasa suara','Speech language')}<select disabled={laras} value={p.language} onChange={e=>patch({language:e.target.value})}>
          <SpeechLanguages arabic={!laras&&!vox} t={t}/></select></label>
        <label>{t('Langkah','Steps')}<input disabled={laras} type="number" min="4" max="64" value={p.steps} onChange={e=>patch({steps:+e.target.value})}/></label>
      </div>
      <label className="check"><input type="checkbox" checked={p.enhance} onChange={e=>patch({enhance:e.target.checked})}/>{t('Redam derau & ratakan volume','Denoise & normalize')}</label>
      <details><summary>Preset</summary>
        <p>{t('Gaya, intonasi, bahasa, langkah, pembersihan, jeda dan kamus. Disimpan di browser.','Style, intonation, language, steps, enhancement, pauses and dictionary. Saved in this browser.')}</p>
        {Object.keys(presets).map(name=><button key={name} disabled={(laras&&presets[name].language!=='id')||(vox&&presets[name].language==='ar')} onClick={()=>patch(presets[name])}>{name}</button>)}
        <button onClick={()=>{
          const name=window.prompt(t('Nama preset','Preset name'))?.trim()
          if(!name)return
          const {narration,curious_questions,contextual,natural,language,steps,enhance,pauses,dictionary}=p
          const next={...presets,[name]:{narration,curious_questions,contextual,natural,language,steps,enhance,pauses,dictionary}}
          try{localStorage.setItem('kimvoice.presets.v1',JSON.stringify(next));setPresets(next)}
          catch{window.alert(t('Gagal menyimpan preset. Periksa ruang penyimpanan browser.','Could not save preset. Check browser storage.'))}
        }}>＋ {t('Simpan preset','Save preset')}</button>
      </details>
      <hr/>
      <h3>{t('Segmen','Segment')} {index+1}</h3>
      <label>{t('Bab','Chapter')}<input value={s.chapter} onChange={e=>change(index,{chapter:e.target.value})}/></label>
      {(s.direction||s.visual||s.rule)&&<details><summary>Storyboard</summary><p>{s.rule}</p><p>{s.visual}</p><p>{s.direction}</p></details>}
      <label>{t('Kecepatan','Speed')} · {s.speed.toFixed(2)}×<input type="range" min=".6" max="1.5" step=".01" value={s.speed} onChange={e=>change(index,{speed:+e.target.value})}/></label>
      <label>{t('Ekspresi · eksperimen','Expression · experimental')}<select disabled={laras} value={s.tone} onChange={e=>change(index,{tone:e.target.value,take:null})}>
        {Object.keys(tones).map(key=><option key={key} disabled={vox&&['sigh','laugh'].includes(key)} value={key}>{toneLabel(key,t)}</option>)}</select></label>
      <details><summary>{t('Potong & volume','Trim & gain')}</summary>
        {(Object.keys(fields) as (keyof typeof fields)[]).map(k=><label key={k}>{fields[k]}<input type="number"
          min={k==='gain'?-24:0} max={k==='gain'?6:15000} value={s[k]} onChange={e=>change(index,{[k]:+e.target.value})}/></label>)}
      </details>
      <details><summary>{t('Jeda otomatis','Smart pauses')} · ms</summary>
        <label className="check"><input type="checkbox" checked={!!p.contextual} onChange={e=>patch({contextual:e.target.checked})}/>{t('Ikuti konteks','Context-aware')}</label>
        <p>{t('Pisah kalimat dulu. Mode konteks memberi ruang sebelum pertanyaan pendek dan memperlambatnya 14%. Jeda manual selalu diutamakan.','Split sentences first. Context adds room before short questions and slows them by 14%. Manual pauses always win.')}</p>
        <label className="check"><input type="checkbox" checked={!!p.curious_questions} onChange={e=>patch({curious_questions:e.target.checked})}/>{t('04 · Penasaran','04 · Curious')}</label>
        <p>{t('Nada akhir naik dan melambat untuk pertanyaan bahasa Indonesia hingga 5 kata. Dengarkan lewat Buat semua.','Raises and slows the ending of Indonesian questions up to 5 words. Listen with Generate all.')}</p>
        <div className="pair">{Object.entries(p.pauses).map(([k,v])=><label key={k}>{pauseNames[k]}<input type="number" min="0" max="15000"
          value={v} onChange={e=>patch({pauses:{...p.pauses,[k]:+e.target.value}})}/></label>)}</div>
      </details>
      <Dictionary natural={!!p.natural} language={s.language||p.language} values={p.dictionary} save={dictionary=>patch({dictionary})} t={t}/>
    </aside></div>
  </>
}
