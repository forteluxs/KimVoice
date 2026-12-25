import {memo} from 'react'

// Group the pixels by intensity so the animation moves a handful of paths.
function wave(side:number){
  const layers=['','','','']
  for(let i=0;i<74;i++){
    const x=i*9
    const center=157+45*Math.sin(i*.107+side*3)-.5*i
    const size=2+7*Math.sin(.063*i+.5)**2+4*Math.sin(i*.19)**2
    for(let j=-14;j<=14;j++){
      const noise=(Math.sin(i*46.7+j*83.3+side)*3571.4)%1
      const strength=1-Math.abs(j)/size+noise*.45
      if(strength<.15)continue
      layers[Math.min(3,Math.floor(strength*3))]+='M'+x+' '+(Math.round(center/9)+j)*9+'h6v6h-6Z'
    }
  }
  return layers
}

const waves=[wave(0),wave(1)]
export const PixelWaves=memo(function PixelWaves(){
  return <div aria-hidden="true" className="pixelWaves">{waves.map((paths,i)=>
    <svg key={i} viewBox="0 0 670 300" preserveAspectRatio="none">
      {paths.map((d,j)=><path key={j} d={d} opacity={.12+j*.12}/>)}
    </svg>)}</div>
})

export const VoiceArt=memo(function VoiceArt(){
  return <svg className="voiceArt" viewBox="-130 -130 260 260" fill="none" aria-hidden="true">
    <defs>
      <linearGradient id="thread" x2="1" y2="1">
        <stop stopColor="#452f86"/><stop offset=".48" stopColor="#6654bb"/><stop offset="1" stopColor="#aa4165"/>
      </linearGradient>
    </defs>
    <g stroke="url(#thread)" strokeWidth=".85">
      {Array.from({length:96},(_,i)=>{
        const angle=i*Math.PI/48
        return <ellipse key={i} rx={73+18*Math.sin(angle*3)} ry={54+13*Math.cos(angle*2)}
          cx={26+7*Math.sin(angle*4)} transform={'rotate('+i*3.75+')'}/>
      })}
    </g>
  </svg>
})
