import {AudioBufferSource,BufferTarget,CanvasSource,Mp4OutputFormat,Output,canEncodeVideo,canEncodeAudio} from 'mediabunny'
import {sizes,type Film} from './story'
import {renderer} from './render'

export async function encode(film:Film,audio:AudioBuffer,signal:AbortSignal,progress:(n:number)=>void){
  const [width,height]=sizes[film.ratio]
  const bitrate=8000000
  if(!await canEncodeVideo('avc',{width,height,bitrate}))throw Error('codec')
  if(!await canEncodeAudio('aac',{sampleRate:audio.sampleRate,numberOfChannels:audio.numberOfChannels})){
    const {registerAacEncoder}=await import('@mediabunny/aac-encoder')
    registerAacEncoder()
  }
  signal.throwIfAborted()
  const canvas=document.createElement('canvas')
  canvas.width=width;canvas.height=height
  const paint=renderer(canvas,film)
  const target=new BufferTarget()
  const output=new Output({format:new Mp4OutputFormat(),target})
  const video=new CanvasSource(canvas,{codec:'avc',bitrate})
  const sound=new AudioBufferSource({codec:'aac',bitrate:192000})
  const fps=30,frames=Math.ceil(audio.duration*fps)
  output.addVideoTrack(video,{frameRate:fps})
  output.addAudioTrack(sound)
  await output.start()
  try{
    await sound.add(audio)
    sound.close()
    for(let i=0;i<frames;i++){
      signal.throwIfAborted()
      paint(i/fps)
      await video.add(i/fps,Math.min(1/fps,audio.duration-i/fps))
      if(i%5===0){
        progress(Math.floor(100*i/frames))
        await new Promise(resolve=>setTimeout(resolve,0))
      }
    }
    signal.throwIfAborted()
    await output.finalize()
    return new Blob([target.buffer!],{type:'video/mp4'})
  }catch(error){
    await output.cancel()
    throw error
  }
}
