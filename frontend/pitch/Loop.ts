import {useEffect,type RefObject} from 'react'

export function useLoop(player:RefObject<HTMLAudioElement|null>,active:boolean,start:number,end:number){
  useEffect(()=>{
    const audio=player.current
    if(!audio||!active)return
    let frame=0
    function check(){
      if(!audio||audio.paused)return
      if(audio.currentTime>=end||audio.currentTime<start-.01)audio.currentTime=start
      frame=requestAnimationFrame(check)
    }
    function play(){
      cancelAnimationFrame(frame)
      check()
    }
    function restart(){
      if(!audio)return
      audio.currentTime=start
      void audio.play().catch(()=>{})
    }
    audio.addEventListener('play',play)
    audio.addEventListener('ended',restart)
    play()
    return ()=>{
      cancelAnimationFrame(frame)
      audio.removeEventListener('play',play)
      audio.removeEventListener('ended',restart)
    }
  },[active,start,end,player])
}
