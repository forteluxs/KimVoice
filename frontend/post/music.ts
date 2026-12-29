import {fullTake,place,track,type Mix,type Asset} from './model'

export type MusicMode='jingle'|'song'|'instrumental'
export type Settings={
  mode:MusicMode,direction?:string,style:string,mood:string,brand:string,lyrics:string,language:'id'|'en',
  vocal:'auto'|'female'|'male'|'duet',bpm:number,seed:number,eco:boolean,cores:number,takes:number,
  spelling:string,auto:boolean
}
export const defaults:Settings={mode:'jingle',style:'Acoustic pop',mood:'Bright',brand:'KimVoice',
  lyrics:'KimVoice, suaramu jadi istimewa',language:'id',vocal:'female',bpm:108,seed:928,eco:true,
  cores:4,takes:1,spelling:'KimVoice = Kim vois',auto:true}

export function request(settings:Settings,seconds:number,preview:boolean){
  const {spelling,auto,mode,direction,...params}=settings
  if(mode!=='instrumental'&&direction?.trim())params.style=[params.style.trim(),direction.trim()].join(', ')
  const lines=mode==='instrumental'?[]:spelling.split('\n').filter(l=>l.trim()).map(l=>l.split('=').map(x=>x.trim()))
  if(lines.some(l=>l.length!==2||!l[0]||!l[1]))throw Error('KimVoice = Kim vois')
  return {...params,mode,brand:mode==='jingle'?params.brand:'',lyrics:mode==='instrumental'?'':params.lyrics,
    seconds,preview,takes:preview?1:params.takes,diction:Object.fromEntries(lines)}
}

// Never layer a generated mix over an existing bed automatically.
export function insertMusic(mix:Mix,a:Asset){
  if(a.duration>mix.seconds*1000||mix.tracks.some(t=>t.role==='music'&&t.clips.length))return null
  const tracks=[...mix.tracks]
  let i=tracks.findIndex(t=>t.role==='music'&&!t.mute)
  if(i===-1){
    if(tracks.length>=12)return null
    i=tracks.push(track('music'))-1
  }
  tracks[i]={...tracks[i],clips:[a.duration===mix.seconds*1000?fullTake(a):place(a,0,mix.seconds*1000)]}
  return {tracks,index:i}
}

export function musicHistory<T extends {kind:string,state:string}>(jobs:T[],swap:boolean){
  const kind=swap?'music_swap':'music'
  return jobs.filter(j=>j.kind===kind&&j.state==='done')
}
