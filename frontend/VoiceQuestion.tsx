import {useEffect,useRef,useState} from 'react'
import type {Translate} from './model'

export function VoiceQuestion({t,audio,pick}:{t:Translate,audio?:File,pick:(file?:File)=>void}){
  const recorder=useRef<MediaRecorder|null>(null)
  const timer=useRef<number|undefined>(undefined)
  const [recording,set]=useState<'idle'|'requesting'|'active'>('idle')
  const [error,fail]=useState('')
  const active=useRef(true)
  useEffect(()=>{
    active.current=true
    return ()=>{
      active.current=false
      window.clearTimeout(timer.current)
      recorder.current?.stream.getTracks().forEach(track=>track.stop())
    }
  },[])
  async function toggle(){
    const previous=recorder.current
    if(previous?.state==='recording'){previous.stop();return}
    let stream:MediaStream|undefined
    fail('')
    try{
      set('requesting')
      stream=await navigator.mediaDevices.getUserMedia({audio:true})
      if(!active.current){stream.getTracks().forEach(track=>track.stop());return}
      const mic=new MediaRecorder(stream)
      recorder.current=mic
      const blobs:Blob[]=[]
      mic.ondataavailable=e=>blobs.push(e.data)
      mic.onstop=()=>{
        window.clearTimeout(timer.current)
        mic.stream.getTracks().forEach(track=>track.stop())
        if(active.current){
          set('idle')
          pick(new File(blobs,['question',mic.mimeType.includes('mp4')?'m4a':'webm'].join('.'),{type:mic.mimeType}))
        }
      }
      mic.start()
      set('active')
      timer.current=window.setTimeout(()=>{if(mic.state==='recording')mic.stop()},25000)
    }catch{
      stream?.getTracks().forEach(track=>track.stop())
      set('idle')
      fail(t('Periksa izin mikrofon atau unggah audio.','Check microphone permission or upload audio.'))
    }
  }
  return <div>
    <div className="row"><button onClick={toggle} disabled={recording==='requesting'}>{recording==='active'?t('Selesai merekam','Stop recording'):t('Rekam pertanyaan','Record question')}</button>
      {audio&&<button onClick={()=>pick()}>× {audio.name}</button>}</div>
    <label>{t('Atau pilih audio pertanyaan · maks. 30 detik','Or choose an audio question · max 30 s')}
      <input type="file" disabled={recording!=='idle'} accept="audio/*" onChange={e=>{pick(e.target.files?.[0]);e.target.value=''}}/></label>
    <small>{t('Saat dikirim, audio pertanyaan disimpan di Studio audio lokal.','When sent, question audio is stored in the local Audio studio.')}</small>
    {error&&<p role="alert">{error}</p>}
  </div>
}
