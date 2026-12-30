import {placement,type Sound} from '../sfx/plan'
import {fit,track,type Asset,type Mix} from './model'

export function insertEffect(mix:Mix,asset:Asset,sound:Sound,ms:number){
  const tracks=[...mix.tracks]
  let index=tracks.findIndex(t=>t.role==='sfx'&&t.clips.length<64)
  if(index<0){
    if(tracks.length===12)return
    index=tracks.push(track('sfx'))-1
  }
  const lane=tracks[index],end=mix.seconds*1000
  const {start,offset}=placement(ms>=end?0:ms,Math.round(sound.sync*1000))
  const clip=fit({asset:asset.id,start,offset,length:Math.round(sound.duration*1000),
    attack:1,release:3,loop:false},end,asset.duration)
  tracks[index]={...lane,clips:[...lane.clips,clip]}
  return {tracks,index,selected:[index,lane.clips.length]}
}
