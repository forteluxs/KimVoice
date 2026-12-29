import {flushSync} from 'react-dom'
import {useEffect,useRef,useState} from 'react'
import {api,media} from '../api'
import {importAsset} from '../post/library'
import {Enhance} from './Enhance'
import {Production,type Features} from './Production'
import {Master,type Report} from '../post/Master'
import type {Translate,Job,Voice} from '../model'
import type {Asset} from '../post/model'
import {Roll} from './Roll'
import {AutoTune} from './AutoTune'
import {empty,record,step,span,region,transpose,patchGroup,type Timeline} from './session'
import {useLoop} from './Loop'
import {DraftControls} from './DraftControls'
import {MAX_EDITS,MAX_CENTS,editNotes,shifts,type Analysis,type Comparison,type Changes,type Note} from './model'
import './pitch.css'

export default function PitchEditor({t,jobs,voices}:{t:Translate,jobs:Job[],voices:Voice[]}){
  const [features,configure]=useState<Features>()
  const [clean,enhanced]=useState<Asset>()
  const [preview,audition]=useState<boolean>()
  const [master,publish]=useState<{id:string,report:Report}>()
  const [assets,list]=useState<Asset[]>([]),[source,pick]=useState('')
  const [ready,enable]=useState(false),[error,warn]=useState('')
  const [expression,support]=useState(false)
  const [canMatch,allowMatch]=useState(false)
  const [reference,choose]=useState('')
  const [match,matched]=useState<Comparison>()
  const [snapshot,remember]=useState<Changes>()
  const [pending,wait]=useState(false),[ticket,track]=useState('')
  const [analysis,show]=useState<Analysis>()
  const [history,update]=useState(empty)
  const changes=history.present
  const gesture=useRef<Timeline|null>(null)
  const anchor=useRef<Note|null>(null)
  const [group,setGroup]=useState<Note[]>([])
  const [extend,rangeMode]=useState(false),[loop,repeat]=useState(false)
  const {start,end}=analysis&&group.length?region(group,analysis.seconds):{start:0,end:0}
  const [note,focus]=useState<Note>(),[output,result]=useState<Asset>()
  const [time,seek]=useState(0),[after,compare]=useState(false)
  const guidePlayer=useRef<HTMLAudioElement>(null)
  const player=useRef<HTMLAudioElement>(null)
  useLoop(player,loop&&end>start,start,end)
  const busy=!!ticket||pending
  const exports=jobs.filter(j=>j.kind==='pitch_master'&&j.state==='done')
  const current=jobs.find(j=>j.id===ticket)
  const selectedEdit=note?changes[note.i]:undefined
  const amount=selectedEdit?.shift??0
  const edits=shifts(changes)
  useEffect(()=>{
    Promise.all([api<{available:boolean,expression?:boolean,reference?:boolean,production?:Features}>('pitch'),api<Asset[]>('post/assets')]).then(([status,items])=>{
      configure(status.production);enable(status.available);support(!!status.expression);allowMatch(!!status.reference)
      list(items)
      pick((status.production?items[0]:items.find(a=>!a.name.startsWith('Pitch ·')))?.id||items[0]?.id||'')
    }).catch(()=>warn(t('Aktifkan server Pitch Editor · docs/P19.md','Start the Pitch Editor server · docs/P19.md')))
  },[])
  useEffect(()=>{
    if(!current||!['done','failed','cancelled'].includes(current.state))return
    if(current.state!=='done'){warn(current.error||'');track('');return}
    let live=true
    api<{result:Analysis|Asset|Comparison|Report|{best:string}}>('jobs/'+current.id).then(async({result:data})=>{
      if(!live)return
      if('lufs' in data){
        publish({id:ticket,report:data})
      }else if('best' in data){
        const items=await api<Asset[]>('post/assets')
        if(live){list(items);reset(data.best)}
      }else if('pairs' in data){
        if(data.reference===reference&&data.base===analysis?.base)matched(data)
      }else if('notes' in data){
        show(data);init(data.notes[0]);result(undefined);compare(false)
      }else{
        list(rows=>[data,...rows])
        if(current.kind==='pitch_enhance'){enhanced(data);audition(true)}
        else if(current.kind==='pitch_split')reset(data.id)
        else{clearPreview();publish(undefined);result(data);compare(true)}
      }
    }).catch(e=>{if(live)warn(e.message)}).finally(()=>{if(live)track('')})
    return ()=>{live=false}
  },[ticket,current?.state])
  function reset(id:string){
    publish(undefined);choose('');matched(undefined);remember(undefined);pick(id);show(undefined);init();result(undefined);compare(false);seek(0);warn('')
  }
  async function send(route:string,payload:object){
    wait(true);warn('');player.current?.pause();guidePlayer.current?.pause()
    try{track(await api<string>(route,payload))}
    catch(e){warn(String(e))}finally{wait(false)}
  }
  async function submit(action:'import'|'analyze'|'compare'|'render'|'split',file?:File){
    wait(true);warn('');player.current?.pause()
    try{
      let asset=source,guide=reference
      if(action==='compare')matched(undefined)
      if(file){
        const imported=await importAsset(file)
        list(rows=>[imported,...rows])
        if(action==='compare'){guide=imported.id;choose(guide)}
        else{asset=imported.id;reset(asset)}
      }
      if(action==='import')return
      if(action==='split'){await send('pitch/split',{asset});return}
      const payload=action==='analyze'?{asset}:
        {asset,base:analysis!.base,...(action==='compare'?{reference:guide}:{edits})}
      await send('pitch',payload)
    }catch(e){warn(String(e))}finally{wait(false)}
  }
  function clearPreview(){
    enhanced(undefined);audition(undefined)
  }
  function init(first?:Note){
    clearPreview()
    gesture.current=null;anchor.current=first??null
    focus(first);setGroup(first?[first]:[]);rangeMode(false);repeat(false);update(empty)
  }
  function select(n:Note,shift=false){
    focus(n)
    if((shift||extend)&&anchor.current&&analysis){
      setGroup(span(analysis.notes,anchor.current,n));rangeMode(false)
    }else if(!group.includes(n)){
      anchor.current=n;setGroup([n])
    }
    if(player.current)player.current.currentTime=Math.max(0,n.start-.18)
  }
  function begin(){gesture.current=history}
  function finish(){gesture.current=null}
  function replace(next:Timeline){
    if(next===history)return
    clearPreview();publish(undefined);update(next);result(undefined);compare(false)
  }
  function change(next:Changes){
    replace(record(gesture.current??history,next))
  }
  function setPitch(n:Note,value:number){
    const base=gesture.current?.present??changes
    change(transpose(base,group.includes(n)?group:[n],value-(base[n.i]?.shift??0)))
  }
  function move(redo:boolean){
    if(!busy&&!gesture.current)replace(step(history,redo))
  }
  const sliders={onPointerDown:begin,onPointerUp:finish,onPointerCancel:finish,onLostPointerCapture:finish,onBlur:finish}
  function applyAuto(proposals:Changes){
    remember(changes)
    change({...changes,...proposals})
    const first=analysis?.notes.find(n=>proposals[n.i])
    if(first)select(first)
  }
  function listen(corrected:boolean){
    const audio=player.current!
    audio.pause()
    flushSync(()=>{audition(undefined);compare(corrected)})
    audio.currentTime=start
    void audio.play()
  }
  function hearClean(next:boolean){
    const audio=player.current!
    const position=audio.ended?0:audio.currentTime
    audio.pause()
    flushSync(()=>audition(next))
    audio.currentTime=position
    void audio.play().catch(()=>warn(t('Coba putar ulang audio.','Try playing the audio again.')))
  }
  const selected=assets.find(a=>a.id===source)
  return <section className="pitchStudio" onKeyDown={e=>{
    if(!analysis||busy||!(e.ctrlKey||e.metaKey)||e.altKey)return
    const key=e.key.toLowerCase()
    if(key==='z'||key==='y'){e.preventDefault();move(key==='y'||e.shiftKey)}
  }}>
    <div className="row"><h1 className="grow">Vocal Editor</h1><span>Synkopa · CPU</span></div>
    <p>{features?.isolation?t('Pisahkan vokal dari lagu atau impor vokal solo. Setiap proses membuat aset baru.','Isolate a song’s vocal or import a solo take. Each edit creates a new asset.'):t('Pilih vokal solo tanpa musik. Hasil koreksi disimpan sebagai aset baru.','Choose a solo vocal without backing music. Corrections create a new asset.')}</p>
    {!ready&&<p role="status">{t('Memerlukan Synkopa CLI','Requires Synkopa CLI')} · docs/P19.md</p>}
    <div className="row">
      <label className="grow">{t('Aset vokal','Vocal asset')}
        <select disabled={busy} value={source} onChange={e=>reset(e.target.value)}>
          {!assets.length&&<option value="">—</option>}
          {assets.map(a=><option key={a.id} value={a.id}>{a.name} · {a.id.slice(0,6)} · {(a.duration/1000).toFixed(1)}s</option>)}
        </select>
      </label>
      <button className="primary" disabled={!ready||!selected||busy||!!analysis} onClick={()=>submit('analyze')}>{t('Analisis nada','Analyze pitch')}</button>
      <label>{t('Impor dan analisis','Import and analyze')} · 0.5–60 s
        <input disabled={!ready||busy} type="file" accept="audio/*" onChange={e=>{
          const f=e.target.files?.[0];e.target.value=''
          if(f)void submit('analyze',f)
        }}/>
      </label>
      {features?.enhance&&<label>{t('Impor vokal tanpa analisis','Import vocal without analysis')}
        <input disabled={busy} type="file" accept="audio/*" onChange={e=>{
          const f=e.target.files?.[0];e.target.value=''
          if(f)void submit('import',f)
        }}/>
      </label>}
      {features?.isolation&&<label>{t('Impor lagu dan pisahkan','Import song and isolate')}
        <input disabled={busy} type="file" accept="audio/*" onChange={e=>{
          const f=e.target.files?.[0];e.target.value=''
          if(f)void submit('split',f)
        }}/>
      </label>}
      {features&&!features.isolation&&<small>Demucs · bash setup-isolation.sh</small>}
    </div>
    {busy&&<div className="row"><progress className="grow" max={current?.total||1} value={current?.progress}/>
      {ticket&&<button onClick={()=>api('cancel/'+ticket,{})}>{t('Batalkan','Cancel')}</button>}</div>}
    {error&&<p role="alert">{error}</p>}
    {analysis&&note&&<>
      {canMatch&&<div className="pitchMode">
        <button disabled={busy} aria-pressed={!reference} onClick={()=>{choose('');matched(undefined)}}>Auto-Tune</button>
        <button disabled={busy} aria-pressed={!!reference} onClick={()=>{if(!reference)choose(assets.find(a=>a.id!==source)?.id||'new')}}>Tune to Reference</button>
      </div>}
      {reference&&<fieldset className="pitchDetail pitchGuide" disabled={busy}>
        <legend>{t('Vokal referensi','Reference vocal')}</legend>
        <label>{t('Pilih rekaman dengan melodi yang sama','Choose a recording of the same melody')}
          <select value={reference} onChange={e=>{choose(e.target.value);matched(undefined)}}>
            <option value="new">{t('Impor vokal solo','Import solo vocal')}</option>
            {assets.filter(a=>a.id!==source).map(a=><option key={a.id} value={a.id}>{a.name} · {a.id.slice(0,6)}</option>)}
          </select>
        </label>
        <button className="primary" disabled={reference==='new'} onClick={()=>submit('compare')}>{t('Bandingkan','Compare')}</button>
        <label>{t('Impor dan bandingkan','Import and compare')}
          <input type="file" accept="audio/*" onChange={e=>{
            const f=e.target.files?.[0];e.target.value=''
            if(f)void submit('compare',f)
          }}/>
        </label>
        {reference!=='new'&&<audio controls ref={guidePlayer} preload="metadata" src={media(reference)} onPlay={()=>player.current?.pause()}/>}
        {match&&<div role="status">{match.trusted?
          match.pairs.length+' / '+analysis.notes.length+t(' nada cocok',' matched notes'):
          t('Melodi atau interval tidak cukup jelas. Pilih referensi lain.','Unclear melody or interval. Choose another reference.')}</div>}
      </fieldset>}
      {expression&&(!reference||match?.trusted)&&<AutoTune reference={match} notes={analysis.notes} changes={changes} locked={busy} t={t} apply={applyAuto}/>}
      {snapshot&&<div><button disabled={busy} onClick={()=>{change(snapshot);remember(undefined)}}>
        {t('Pulihkan edit sebelum koreksi otomatis','Restore edits before automatic correction')}</button></div>}
      <DraftControls key={analysis.asset+analysis.base} analysis={analysis} changes={changes} apply={change} locked={busy} t={t}/>
      <div className="pitchTools row">
        <button disabled={busy||!history.past.length} onClick={()=>move(false)} title="Ctrl + Z">↶ {t('Urungkan','Undo')}</button>
        <button disabled={busy||!history.future.length} onClick={()=>move(true)} title="Ctrl + Shift + Z">↷ {t('Ulangi','Redo')}</button>
        <button disabled={busy} aria-pressed={extend} onClick={()=>{anchor.current=note;rangeMode(!extend)}}>
          {extend?t('Pilih nada akhir','Pick last note'):t('Pilih rentang','Select range')}</button>
        <button disabled={busy||group.length===1} onClick={()=>{anchor.current=note;setGroup([note]);rangeMode(false)}}>
          {t('Satu nada','Single note')}</button>
        <button disabled={busy} aria-pressed={loop} onClick={()=>repeat(!loop)}>↻ Loop</button>
        <strong aria-live="polite">{group.length} {t('dipilih','selected')} · {start.toFixed(2)}–{end.toFixed(2)} s</strong>
      </div>
      <Roll {...{analysis,changes,note,group,select,setPitch,time,t,locked:busy,begin,finish,loop,start,end}}/>
      <small>{t('Shift + klik untuk memilih rentang. Geser blok terpilih atau tekan ↑ ↓ untuk 1 cent, Shift untuk 10. Garis jingga menunjukkan nada asli.','Shift-click to select a range. Drag a selected block or press ↑ ↓ for 1 cent, Shift for 10. Orange shows the original pitch.')}</small>
      <div className="pitchDetail">
        <div><strong>#{note.i+1} · {note.nearest}</strong><br/>{note.start.toFixed(3)} – {note.end.toFixed(3)} s</div>
        <div>{t('Deviasi awal','Original offset')}<br/><strong>{note.cents>0?'+':''}{note.cents} ct</strong></div>
        <label>{t('Koreksi','Adjustment')} · {amount} ct
          <input {...sliders} type="range" min={-MAX_CENTS} max={MAX_CENTS} disabled={busy} value={amount} onChange={e=>setPitch(note,+e.target.value)}/></label>
        <button disabled={busy} onClick={()=>change(editNotes(changes,group,n=>({shift:-n.cents})))}>{t('Pas ke nada','Snap to note')}</button>
        {expression&&<>
          <label>{t('Redam vibrato & drift','Reduce vibrato & drift')} · {Math.round((selectedEdit?.drift||0)*100)}%
            <input {...sliders} type="range" min={0} max={100} disabled={busy} value={Math.round((selectedEdit?.drift||0)*100)}
              onChange={e=>change(patchGroup(changes,group,{drift:+e.target.value/100}))}/></label>
          <label>Formant · {selectedEdit?.formant||0} ct
            <input {...sliders} type="range" min={-MAX_CENTS} max={MAX_CENTS} disabled={busy} value={selectedEdit?.formant||0}
              onChange={e=>change(patchGroup(changes,group,{formant:+e.target.value}))}/></label>
        </>}
        <button disabled={!group.some(n=>changes[n.i])||busy} onClick={()=>change(patchGroup(changes,group,{shift:0,drift:0,formant:0}))}>{t('Reset pilihan','Reset selection')}</button>
      </div>
      {group.length>1&&<small>{t('Kontrol menampilkan nada aktif. Koreksi relatif menjaga interval. Snap, formant dan redaman berlaku untuk semua nada terpilih.','Controls show the active note. Relative shifts preserve intervals. Snap, formant and damping affect all selected notes.')}</small>}
      {edits.length>MAX_EDITS&&<p role="alert">{t('Maksimal 512 nada per render. Reset beberapa nada atau urungkan edit.','Render up to 512 edits. Reset some notes or undo edits.')}</p>}
      <div className="row">
        <button disabled={busy||!edits.length||edits.length>MAX_EDITS} className="primary" onClick={()=>submit('render')}>{t('Render koreksi','Render edits')} · {edits.length}</button>
        <button disabled={busy} onClick={()=>listen(false)}>▶ A · {t('Asli','Original')}</button>
        {output&&<><button disabled={busy} onClick={()=>listen(true)}>▶ B · {t('Koreksi','Edited')}</button>
          <a href={media(output.id)} download="KimVoice-vocal.wav">WAV ↓</a></>}
      </div>
    </>}
    {source&&<div className="row"><strong>{preview===undefined?(after?'B':'A'):preview?'Enhance B':'Enhance A'}</strong>
      <audio ref={player} className="grow" controls preload="metadata" onPlay={()=>guidePlayer.current?.pause()} onTimeUpdate={e=>seek(e.currentTarget.currentTime)}
        src={media(preview&&clean?clean.id:output&&(after||preview===false)?output.id:source)}/></div>}
    {features?.enhance&&selected&&<Enhance t={t} asset={output||selected} output={clean}
      ai={!!features.rnnoise} preview={!!preview} locked={busy||!!edits.length&&!output}
      audition={hearClean} use={reset} send={send}/>}
    {features&&selected&&<Production t={t} clean={clean} preview={preview} chooseMaster={b=>{player.current?.pause();audition(b)}} features={features} asset={output||selected}
      voices={voices} busy={busy} dirty={!!edits.length&&!output} send={send}/>}
    {!!exports.length&&<label>{t('Riwayat master','Master history')}
      <select disabled={busy} value={master?.id||''} onChange={e=>{warn('');publish(undefined);track(e.target.value)}}>
        <option value="">—</option>
        {exports.map(j=><option key={j.id} value={j.id}>{new Date(j.created).toLocaleString()} · {j.id.slice(0,8)}</option>)}
      </select>
    </label>}
    {master&&<Master key={master.id} {...master} t={t}/>}
  </section>
}
