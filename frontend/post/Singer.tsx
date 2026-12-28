import {useState} from 'react'
import {Vocals,type Controls} from './Vocals'
import type {Translate,Voice} from '../model'
import type {Note,Score} from './model'

const midiName=(n:number)=>['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B'][n%12]+(Math.floor(n/12)-1)

export function Singer({t,score,update,voices,submit,busy,...controls}:Controls & {t:Translate,score:Score,voices:Voice[],
  update:(score:Score)=>void,submit:()=>void,busy:boolean}){
  const [selected,pick]=useState(0)
  const {notes,bpm}=score
  const index=Math.min(selected,notes.length-1),note=notes[index]
  const edit=(patch:Partial<Score>)=>update({...score,...patch})
  const patch=(p:Partial<Note>)=>edit({notes:notes.map((n,i)=>i===index?{...n,...p}:n)})
  const duration=notes.reduce((sum,n)=>sum+n.beats*60/bpm,0)
  const invalid=duration>60||notes.some(n=>!n.lyric)||notes.every(n=>n.lyric==='-')
  return <div className="jpBox">
    <div className="row"><strong className="grow">AI Singing Voice <small>β · OmniVoice + WORLD</small></strong>
      <select aria-label={t('Suara','Voice')} value={score.voice||''} onChange={e=>edit({voice:e.target.value||null})}>
        <option value="">OmniVoice</option>{voices.filter(v=>!v.archived).map(v=><option value={v.id} key={v.id}>{v.name}</option>)}</select>
      <select aria-label={t('Bahasa lirik','Lyric language')} value={score.language} onChange={e=>edit({language:e.target.value})}>
        <option value="id">Indonesia</option><option value="en">English</option><option value="ar">العربية</option></select>
    </div>
    <p>{t('Pilih nada lalu isi satu suku kata. Gunakan - untuk jeda. Coba frasa pendek dulu.','Select a note and enter one syllable. Use - for a rest. Try short phrases first.')}</p>
    <div className="jpNotes">{notes.map((n,i)=><button key={i} aria-pressed={index===i} onClick={()=>pick(i)}
      style={{flexGrow:n.beats}}><small>{n.lyric==='-'?'—':midiName(n.midi)}</small>
      <i style={{bottom:(n.midi-40)*1.3+30}}/>{n.lyric||'…'}</button>)}
      <button disabled={notes.length>=32} onClick={()=>{edit({notes:[...notes,{...note,reading:'',lyric:'la'}]});pick(notes.length)}}>＋</button></div>
    <div className="row">
      <label>{t('Suku kata','Syllable')}<input maxLength={32} value={note.lyric} onChange={e=>patch({reading:'',lyric:e.target.value.replace(/\s/g,'')})}/></label>
      <label>{t('Pelafalan','Reading')}<input disabled={note.lyric==='-'} placeholder="é · ê · è" value={note.reading||''} maxLength={32}
        onChange={e=>patch({reading:e.target.value.replace(/\s/g,'')})}/></label>
      <label>{t('Nada','Pitch')}<select value={note.midi} onChange={e=>patch({midi:+e.target.value})}>
        {Array.from({length:40},(_,i)=><option value={i+40} key={i}>{midiName(i+40)}</option>)}</select></label>
      <label>{t('Ketuk','Beats')}<select value={note.beats} onChange={e=>patch({beats:+e.target.value})}>
        {Array.from(new Set([.5,.75,1,1.25,1.5,2,3,4,note.beats])).sort((a,b)=>a-b).map(n=><option key={n}>{n}</option>)}</select></label>
      <label>BPM · {bpm}<input type="range" min={60} max={180} value={bpm} onChange={e=>edit({bpm:+e.target.value})}/></label>
      <label>Vibrato · {score.vibrato} ct<input type="range" max={70} value={score.vibrato} onChange={e=>edit({vibrato:+e.target.value})}/></label>
      <button disabled={notes.length===1} onClick={()=>edit({notes:notes.filter((_,i)=>i!==index)})}>{t('Hapus nada','Delete note')}</button>
      <button disabled={busy||invalid} onClick={submit}>
        PSOLA · {duration.toFixed(2)} s</button>
    </div>
    <Vocals {...controls} {...{score,index,t,update,busy}} invalid={invalid}/>
  </div>
}
