export type Reference={id:string,start:number,seconds:number,score:number,mos:number|null,consistency:number|null,speaker:number,transcript:string,language:string,style:string}
export type Voice = {references?:Reference[],revision:number,notes?:string,category?:string,favorite?:boolean,archived?:boolean,id:string,name:string,design:string,transcript:string,adapter:string|null}
export type ProjectRef = {id:string,title:string,revision:number}
export type Library = {providers?:string[],voices:Voice[],adapters:{id:string,name:string,loss:number,samples:string[],steps:number,language:string,base:string,seconds?:number,rank?:number,learning_rate?:number,seed?:number}[],projects:ProjectRef[],model:string,loaded:boolean,rate:number}
export type Scene = {
  language?:string|null,speaker?:string|null,reading?:string|null,visual?:string, direction?:string, rule?:string,
  text:string, chapter:string, voice:string|null, speed:number, pause:number|null,
  paragraph:boolean, gain:number, trim_start:number,trim_end:number,tone:string,take:string|null
}
export const narrations = {
  original:['Asli','Original'],dakwah:['Dakwah','Sermon'],storytelling:['Bercerita','Storytelling'],
  documentary:['Dokumenter','Documentary'],podcast:['Podcast','Podcast'],
  motivation:['Motivasi','Motivational'],audiobook:['Buku audio','Audiobook']
} as const
export type Project = {
  natural?:boolean,quality?:'off'|'audio'|'asr',repair?:boolean,retry_limit?:number,
  provider?:'omnivoice'|'laras'|'voxcpm2',
  narration?:keyof typeof narrations,
  curious_questions?:boolean,contextual?:boolean,title:string,language:string, steps:number, enhance:boolean,
  dictionary:Record<string,string>, pauses:Record<string,number>, scenes:Scene[]
}
export type Job = {id:string,parent?:string,edition?:number,action?:string,language?:string,kind:string,title:string,progress:number,total:number,state:string,error?:string,created:string}
export type Track = {raw_ms?:number,clip?:string,start:number,end:number,index:number,gap:number}
export type Render = Job & {payload:{project:Project,only:number|null,master?:import('./Master').Settings},result:{checks?:import('./Master').Check[],timeline:Track[],duration:number}}
export type Translate = (id:string,en:string)=>string
export type Stamp = Pick<ProjectRef,'id'|'revision'>
export type Draft = {project:Project,stamp?:Stamp}
export const scene = (text='',voice:string|null=null,chapter='01'):Scene => ({
  text,voice,chapter,speed:1,pause:null,gain:0,paragraph:false,trim_start:0,trim_end:0,tone:'neutral',take:null
})
export const blank = ():Project=>({
  narration:"original",curious_questions:true,contextual:true,title:'Studio 01',language:'id',steps:16,enhance:true,scenes:[scene()],
  pauses:{comma:250,period:700,question:1200,exclamation:900,paragraph:1500,chapter:2500},
  dictionary:{'SWT':'subhanahu wa taala','SAW':'sallallahu alaihi wasallam'}
})

export function quickProject(text:string,language:string,natural:boolean,voice:string|null):Project {
  const script=text.trim()
  const title=Array.from(script.split('\n')[0]).slice(0,70).join('')
  return {...blank(),language,natural,title,scenes:split(scene(script,voice),false)}
}

export function split(source:Scene, commas:boolean) {
  if(source.reading)return [source]
  const lines=source.text.trim().split(/\n+/).filter(line=>line.trim())
  const parts=lines.flatMap((line,n)=>{
    const chunks:string[]=[]
    let part=''
    for(const word of line.trim().split(/\s+|(?<=—)(?=\S)/u)){
      part+=(part?' ':'')+word
      const tail=word.replace(/[”"'’»)\]]+$/u,'')
      if(/^(?:dr|prof|mr|mrs|ms|ust|qs|no|jl|drs|sdr|h|hj|[A-Z]|(?:[a-z]\.)+[a-z])\.$/i.test(tail))continue
      if((tail.endsWith("—") && part!=="—")||/[.!?؟؛…:;]$/.test(tail)||(commas&&/[,،]$/.test(tail))){
        chunks.push(part)
        part=''
      }
    }
    if(part)chunks.push(part)
    return chunks.map((text,i)=>({...source,text,paragraph:i===chunks.length-1 && n<lines.length-1,
      pause:null as number|null,trim_start:0,trim_end:0,take:null}))
  })
  if(parts.length<2)return [source]
  const last=parts.at(-1)
  if(last){last.pause=source.pause;last.paragraph=source.paragraph}
  return parts
}

export type Video = {title:string,chapters:{title:string,rule?:string,cues:{text:string,voice?:string,visual?:string}[]}[]}
export function fromVideo(video:Video):Project {
  const scenes=video.chapters.flatMap(ch=>ch.cues.filter(c=>c.text.trim()).map(c=>({...scene(c.text,null,ch.title),visual:c.visual,direction:c.voice,rule:ch.rule})))
  return {...blank(),title:video.title,scenes:scenes.length?scenes:[scene()]}
}

export function toVideo(render:Render) {
  const {project}=render.payload
  type Chapter={title:string,rule:string,duration:number,cues:{text:string,start:number,end:number,voice:string,visual:string}[]}
  const chapters:Chapter[]=[]
  let offset=0
  for(const item of render.result.timeline){
    const s=project.scenes[item.index]
    if(chapters.at(-1)?.title!==s.chapter){
      offset=item.start
      chapters.push({title:s.chapter,rule:s.rule||"",duration:0,cues:[]})
    }
    const ch=chapters[chapters.length-1]
    ch.cues.push({text:s.text,start:item.start-offset,end:item.end-offset,voice:s.direction||'',visual:s.visual||''})
    ch.duration=item.end+item.gap-offset
  }
  return {title:project.title,chapters}
}
