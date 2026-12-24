import {useEffect,useRef,useState} from 'react'
import WaveSurfer from 'wavesurfer.js'
import {Master,Review} from './Master'
import {Mixer} from './Mixer'
import {position} from './mix'
import {media,videoCreate,videoPublish} from './api'
import type {Render,Translate} from './model'

function time(ms:number){
  return Math.floor(ms/60000)+':'+String(Math.floor(ms/1000)%60).padStart(2,'0')
}

export function Player({video,record,t,close,notify,submit,busy}:{submit:(request:Promise<string>)=>void,busy:boolean,video:boolean,record:Render,t:Translate,close:()=>void,notify:(msg:string)=>void}){
  const container=useRef<HTMLDivElement>(null)
  const player=useRef<WaveSurfer|null>(null)
  const [playing,setPlaying]=useState(false)
  const clock=useRef<HTMLSpanElement>(null)
  const [active,setActive]=useState(0)
  const [ready,setReady]=useState(false)
  const {timeline,duration}=record.result
  const [mix,setMix]=useState(false)
  const [selected,select]=useState(0)
  const [loop,setLoop]=useState(false)
  const [zoom,setZoom]=useState(1)
  const [scroll,setScroll]=useState(0)
  const current=timeline[selected]
  const repeat=useRef<typeof current|null>(null)
  const editable=timeline.every(x=>x.clip&&x.raw_ms!==undefined)
  function jump(i:number){
    const target=timeline[i]
    select(i)
    repeat.current=loop?target:null
    player.current?.setTime(target.start/1000)
    if(zoom>1)player.current?.setScrollTime(target.start/1000)
  }
  function toggleEditor(){
    if(mix){
      setZoom(1)
      repeat.current=null
      setLoop(false)
    }
    setMix(!mix)
  }
  function toggleLoop(){
    repeat.current=loop?null:current
    if(!loop)player.current?.setTime(current.start/1000)
    setLoop(!loop)
  }
  useEffect(()=>{
    const ws=WaveSurfer.create({container:container.current!,url:media(record.id),barWidth:2,barGap:2,
      height:52,barRadius:2,waveColor:'#868ca9',progressColor:'#22bb91',cursorColor:'#ff946a'})
    player.current=ws
    ws.on('ready',()=>setReady(true))
    ws.on('play',()=>setPlaying(true))
    ws.on('pause',()=>setPlaying(false))
    ws.on('timeupdate',s=>{
      const track=repeat.current
      if(track&&ws.isPlaying()&&s*1000>=track.end){
        ws.setTime(track.start/1000)
        return
      }
      if(clock.current)clock.current.textContent=time(s*1000)
      const i=position(timeline,s*1000)
      setActive(s*1000<timeline[i].end?i:-1)
    })
    ws.on('finish',()=>{
      if(repeat.current)void ws.play(repeat.current.start/1000)
    })
    ws.on('interaction',s=>{
      const i=position(timeline,s*1000)
      select(i)
      if(repeat.current)repeat.current=timeline[i]
    })
    ws.on('scroll',start=>setScroll(start*1000))
    ws.on('error',err=>notify(err.message))
    return ()=>ws.destroy()
  },[record.id])
  useEffect(()=>{
    const ws=player.current
    if(!ready||!ws)return
    const resize=()=>{
      ws.zoom((ws.getWidth()*zoom)/ws.getDuration())
      if(zoom===1)setScroll(0)
    }
    resize()
    const observer=new ResizeObserver(resize)
    observer.observe(container.current!)
    return ()=>observer.disconnect()
  },[zoom,ready,duration])
  return <footer className={mix?'expanded':''}>
    <div className="row">
      <button aria-label={playing?t("Jeda audio","Pause audio"):t("Putar","Play")} disabled={!ready} className="primary" onClick={()=>player.current?.playPause()}>{playing?'Ⅱ':'▶'}</button>
      <b>{record.title}</b><small><span ref={clock}>0:00</span> / {time(duration)}</small><span className="grow"/>
      {['wav','mp3','srt'].map(ext=><a key={ext} download={record.title+'.'+ext} href={media(record.id,ext)}>↓ {ext.toUpperCase()}</a>)}
      {video&&record.payload.only==null&&<button onClick={async()=>{
        await videoCreate(record);notify(t('Salinan naskah dan timing tersimpan di KimvidGen','Script and timing copied to KimvidGen'))
      }}>{t('Kirim naskah + waktu','Send script + timing')} ↗</button>}
      {video&&record.payload.only==null&&<button onClick={async()=>{
        await videoPublish(record);notify(t('Salinan dengan audio siap di gateway KimvidGen','Copy with audio ready in the KimvidGen gateway'))
      }}>{t('Kirim VO + timing','Send VO + timing')} ↗</button>}
      <button aria-expanded={mix} onClick={toggleEditor}>{mix?t('Ringkas','Collapse'):t('Edit audio','Edit audio')}</button>
      <button aria-label={t('Tutup pemutar','Close player')} onClick={close}>×</button>
    </div>
    {mix&&<div className="row transport">
      <button disabled={!selected} aria-label={t('Segmen sebelumnya','Previous segment')} onClick={()=>jump(selected-1)}>‹</button>
      <select aria-label={t('Pilih segmen','Select segment')} value={selected} onChange={e=>jump(+e.target.value)}>
        {timeline.map((x,i)=><option value={i} key={x.index}>{x.index+1} · {time(x.start)} · {record.payload.project.scenes[x.index].text.slice(0,70)}</option>)}
      </select>
      <button disabled={selected===timeline.length-1} aria-label={t('Segmen berikutnya','Next segment')} onClick={()=>jump(selected+1)}>›</button>
      <button disabled={!ready} aria-pressed={loop} className={loop?'active':''} onClick={toggleLoop}>↻ {t('Ulang segmen','Loop segment')}</button>
      <label>Zoom <select disabled={!ready} value={zoom} onChange={e=>setZoom(+e.target.value)}>
        {[1,2,4,8,16].map(z=><option key={z} value={z}>{z}×</option>)}
      </select></label>
    </div>}
    <div ref={container}/>
    <div className="trackWindow">
      <div className="timeline" style={{width:zoom*100+'%',transform:'translateX('+(-100*scroll/duration)+'%)'}}>
        {timeline.map((x,i)=><button key={x.index} title={record.payload.project.scenes[x.index].text}
          aria-label={t('Segmen ','Segment ')+(x.index+1)} aria-pressed={i===selected}
          className={i===active?'active':''}
          style={{width:100*(x.end-x.start)/duration+'%',marginRight:100*x.gap/duration+'%'}}
          onClick={()=>jump(i)}>{x.index+1}</button>)}
      </div>
    </div>
    <div hidden={!mix}>
      <p className="caption">{record.payload.project.scenes[current.index].text}</p>
      <Review record={record} t={t} jump={jump}/>
      <Master record={record} t={t} submit={submit} busy={busy} at={current.start}/>
      {record.payload.master?null:editable?<Mixer record={record} selected={selected} t={t} submit={submit} busy={busy}/>:
        <small>{t('Hasil lama. Pilih Salin naskah di Antrean & riwayat lalu Buat semua untuk mengedit audio.','Legacy render. Use Copy script in Queue & history, then Generate all to enable editing.')}</small>}
    </div>
  </footer>
}
