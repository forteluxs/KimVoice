export type Sound={id:string,name:string,group:string,tags:string[],sync:number,duration:number,duck:number,blob?:Blob}
export type EffectCue={start:number,text:string,effect?:string}
export type Hit={sound:Sound,start:number,offset:number,db:number}
const styles={
  food:['pop-large-in','swish-soft','pop-medium-bubble','sting-playful-short'],
  cinema:['impact-deep-firm','reverse-whoosh-short-soft','impact-medium-soft','sting-bold-short'],
  minimal:['pop-small-in','','click-button-soft','shimmer-short-soft'],
  kids:['move-bounce','zip-in-soft','pop-large-bubble','celebration-confetti'],
  comic:['impact-medium-firm','swish-medium','impact-light-firm','impact-deep-soft'],
  education:['foley-card-touch','','foley-card-slide','props-book-close'],
  social:['pop-large-in','whoosh-fast-soft','pop-medium-in','sting-bright-short'],
} as const
export type Preset=keyof typeof styles
export const presets=Object.keys(styles) as Preset[]

// At frame zero keep the attack. Later events trim any pre-roll outside the film.
export function placement(at:number,sync:number){
  const delta=at===0?0:at-sync
  return {start:Math.max(0,delta),offset:Math.max(0,-delta)}
}
export function plan(events:EffectCue[],duration:number,sounds:Sound[],style:Preset,layer:boolean){
  const byId=new Map(sounds.map(s=>[s.id,s]))
  const [first,transition,normal,closing]=styles[style]
  let last=-Infinity
  const hits:Hit[]=[]
  events.forEach(({start:at,text,effect},i)=>{
    const gap=(events[i+1]?.start??duration)-at
    const manual=effect!==undefined
    if(effect===''||(!manual&&at-last<(transition?0.65:1.5)))return
    const price=/\brp\s*\d|\bharga\b|\bprice\b|\$\d|\bribu\b/i.test(text)
    const special=style==='food'||style==='social'
    let target:string=normal
    if(manual)target=effect
    else if(special&&price)target='money-coin-drop'
    else if(!i)target=first
    else if(i===events.length-1)target=closing
    else if(special&&/promo|diskon|sale|baru|new/i.test(text))target='shimmer-short-soft'
    function add(id:string,db:number){
      const sound=byId.get(id)
      if(!sound)throw Error(id)
      hits.push({sound,...placement(at,sound.sync),db})
    }
    const sound=byId.get(target)
    const short=!manual&&sound&&sound.duration-sound.sync>gap+.08
    if(!manual&&layer&&transition&&at-last>=1.25&&at>=.5&&gap>=.6)add(transition,-5)
    const fallback=style==='education'?'foley-card-touch':'pop-small-in'
    add(short?fallback:target,0)
    last=at
  })
  return hits
}
