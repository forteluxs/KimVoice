import type {Cue} from './Captions'

export type Word=Cue & {confidence:number,lang:string}
export type TimedLine=Cue & {words?:Word[],timing?:[number,number][],speaker?:string}
export type Hit={first:number,count:number,refs:string[]}
export type Verse={ref:string,arabic:string,id:string,en:string}

export function synced(line:TimedLine){
  const parts=line.text.trim().split(/\s+/)
  if(parts.length!==line.words?.length)return []
  return line.words.map((w,i)=>({...w,text:parts[i],start:line.timing?.[i][0]??w.start,end:line.timing?.[i][1]??w.end}))
}

export function clip(lines:TimedLine[],first:number,last:number){
  const rows=lines.slice(first,last+1)
  if(!rows.length)return
  const start=rows[0].start,end=rows.at(-1)!.end
  if(end-start<500||end-start>60000)return
  const cues=rows.flatMap(line=>{
    const words=synced(line)
    return (words.length?words:[line]).map(w=>({start:(w.start-start)/1000,end:(w.end-start)/1000,text:w.text}))
  })
  return {start,end,cues}
}

type Passage={file:File,cues:{start:number,end:number,text:string}[]}
let pending:Passage|undefined
export function openPassage(p:Passage){
  pending=p
  location.hash='motion'
}
export function consumePassage(){
  const p=pending
  pending=undefined
  return p
}
