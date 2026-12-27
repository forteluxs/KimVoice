import {useRef,useState} from 'react'
import {media} from './api'
import {PixelWaves,VoiceArt} from './SoundArt'
import {SpeechLanguages} from './SpeechLanguages'
import {quickProject,type Project,type Translate,type Voice} from './model'

export type QuickDraft={text?:string,language:string,voice:string,natural:boolean}
export type QuickProps={
  draft:QuickDraft,change:(draft:QuickDraft)=>void,busy:boolean,
  generate:(project:Project)=>void,edit:(project:Project)=>void
}
type Props=QuickProps & {voices:Voice[],t:Translate,go:(page:string)=>void}

const examples:Record<string,string>={
  id:'Pernahkah kamu mendengar suara hujan di pagi hari? Pejamkan mata, dan dengarkan ceritanya.',
  en:'Have you ever listened to the rain in the morning? Close your eyes and let the story unfold.',
  ar:'هَلْ سَمِعْتَ صَوْتَ الْمَطَرِ فِي الصَّبَاحِ؟ أَغْمِضْ عَيْنَيْكَ وَاسْتَمِعْ إِلَى الْحِكَايَةِ.'
}

export function QuickSpeech({voices,t,go,draft,change,busy,generate,edit}:Props){
  const {language,natural}=draft
  const text=draft.text??examples[language]??examples.id
  const [query,search]=useState('')
  const [playing,play]=useState('')
  const [failed,fail]=useState(false)
  const audio=useRef<HTMLAudioElement>(null)
  const voice=voices.find(v=>v.id===draft.voice)
  const invalid=!text.trim()||!!draft.voice&&!voice
  const visible=voices.filter(v=>v.name.toLowerCase().includes(query.trim().toLowerCase()))
  const patch=(data:Partial<QuickDraft>)=>change({...draft,...data})
  function preview(id:string){
    const player=audio.current!
    const same=player.getAttribute('src')===media(id)
    if(!player.paused&&same){player.pause();return}
    fail(false)
    if(!same)player.src=media(id)
    void player.play().catch(e=>{if(e.name!=='AbortError')fail(true)})
  }
  function run(action:(p:Project)=>void){
    audio.current?.pause()
    action(quickProject(text,language,natural,voice?.id??null))
  }
  const actions=[
    ['voices',t('Kloning suara','Voice cloning'),'M8 11V6a4 4 0 0 1 8 0v5a4 4 0 0 1-8 0ZM5 11a7 7 0 0 0 14 0M12 18v4'],
    ['transcripts',t('Transkripsi','Transcription'),'M4 3h16v18H4zM8 8h8M8 12h8M8 16h4'],
    ['tools',t('Studio audio','Audio studio'),'M3 9v6m5-11v16m4-13v10m5-14v18m4-12v6']
  ]
  return <div className={'quickStage'+(playing?' sounding':'')}>
    <PixelWaves/><VoiceArt/>
    <div className="quickLinks">
      <strong><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 10v4m4-8v12m5-16v20m5-16v12m4-8v4"/></svg>{t('Teks ke suara','Text to speech')}</strong>
      {actions.map(([page,label,path])=><button key={page} onClick={()=>go(page)}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d={path}/></svg>{label}</button>)}
    </div>
    <div className="quickCard">
      <div className="quickProfiles">
        <div className="quickHead"><b aria-live="polite" title={voice?.name}>{voice?.name??t('Pilih suara','Choose voice')}</b>
          <button onClick={()=>go('voices')}>{t('Pustaka','Library')} ({voices.length}) ↗</button></div>
        <div className="findVoice">
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
          <input type="search" value={query} onChange={e=>search(e.target.value)} aria-label={t('Cari suara','Search voices')} placeholder={t('Cari suara','Search voices')}/>
        </div>
        <audio ref={audio} onPlaying={e=>play(voices.find(v=>media(v.id)===e.currentTarget.getAttribute('src'))?.id??'')}
          onPause={()=>play('')} onEnded={()=>play('')}/>
        <div className="quickList">
          {!query&&<button className="voicePick" aria-pressed={!draft.voice} onClick={()=>patch({voice:''})}>
            <i className="voiceOrb"/><span>OmniVoice</span><small>{t('Bawaan','Default')}</small></button>}
          {visible.map(v=><div className="voiceOption" key={v.id}>
            <button className="voicePick" aria-pressed={voice?.id===v.id} onClick={()=>patch({voice:v.id})}>
              <i className="voiceOrb" style={{filter:'hue-rotate('+parseInt(v.id.slice(0,4),16)%360+'deg)'}}/>
              <span>{v.name}</span></button>
            <button className="voicePlay" aria-label={(playing===v.id?t('Jeda ','Pause '):t('Dengar ','Listen to '))+v.name}
              onClick={()=>preview(v.id)}>{playing===v.id?'Ⅱ':'▶'}</button>
          </div>)}
          {!visible.length&&<button onClick={()=>{if(query)search('');else go('voices')}}>{query?t('Hapus pencarian','Clear search'):t('＋ Tambah suara','＋ Add voice')}</button>}
        </div>
        {draft.voice&&!voice&&<small role="alert">{t('Pilih ulang suara.','Select another voice.')}</small>}
        {failed&&<small role="alert">{t('Cek sampel di pustaka.','Check the sample in your library.')}</small>}
      </div>
      <div className="quickScript">
        <div className="quickHead"><b>{t('Naskah','Script')}</b>
          <select aria-label={t('Bahasa suara','Speech language')} value={language} onChange={e=>patch({language:e.target.value})}>
            <SpeechLanguages arabic t={t}/></select>
        </div>
        <textarea dir="auto" maxLength={2000} aria-label={t('Naskah cepat','Quick script')} value={text}
          placeholder={t('Tulis atau tempel naskah…','Write or paste your script…')} onChange={e=>patch({text:e.target.value})}/>
        <div className="scriptOptions"><label><input type="checkbox" checked={natural} onChange={e=>patch({natural:e.target.checked})}/>{t('Narasi natural','Natural narration')}</label>
          <small>{text.length} / 2000</small>
        </div>
        <div className="quickFooter">
          <button disabled={invalid} onClick={()=>run(edit)}>{t('Buka di editor','Open in editor')} ↗</button>
          <button className="primary" disabled={busy||invalid} onClick={()=>run(generate)}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 10v4m4-8v12m5-16v20m5-16v12m4-8v4"/></svg>
            {busy?t('Memproses…','Processing…'):t('Buat suara','Generate speech')}</button>
        </div>
      </div>
    </div>
  </div>
}
