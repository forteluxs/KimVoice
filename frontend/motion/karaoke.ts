import type {Cue} from './story'

export function lyricLines(script:string){
  return script.split(/\r?\n/).map(line=>line.replace(/^\s*\[(?:intro|verse|pre-?chorus|chorus|bridge|outro|instrumental|hook)(?:\s+\d+)?\]\s*/i,'').trim()).filter(Boolean)
}

export function lrc(cues:Cue[]){
  return cues.map(({start,text})=>{
    const cs=Math.round(start*100)
    const digits=(n:number)=>String(n).padStart(2,'0')
    return '['+digits(Math.floor(cs/6000))+':'+digits(Math.floor(cs/100)%60)+'.'+digits(cs%100)+']'+text.replace(/[\r\n]+/g,' ')
  }).join('\n')+'\n'
}

export function fraction(start:number,end:number,time:number){
  return Math.max(0,Math.min(1,(time-start)/Math.max(.001,end-start)))
}
