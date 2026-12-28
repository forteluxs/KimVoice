import type {Job,Translate} from '../model'

export type LiveMusic={
  stage:'startup'|'checking'|'loading'|'inference'|'streaming'|'finishing'
  take:number,attempt:number,steps:number,cores:number,eta:number|null,previous_error:string|null,
  frames?:number,cpu?:number,rss_mb?:number,available_mb?:number
}

export function duration(seconds:number){
  return Math.floor(seconds/60)+'m '+String(seconds%60).padStart(2,'0')+'s'
}

export function progressLabel(job:Job,t:Translate,live?:LiveMusic){
  if(job.state==='queued')return t('Menunggu','Queued')
  if(job.state==='stopping')return t('Menghentikan','Stopping')
  if(job.kind!=='music')return t('Diproses','Running')
  if(!live)return t('Menyiapkan render','Preparing render')
  const names={
    checking:t('Memeriksa cache','Checking cache'),
    startup:t('Menyiapkan ACE','Starting ACE'),
    loading:t('Memuat model','Loading model'),
    inference:t('Menyusun musik','Generating music'),
    streaming:t('Menerima audio','Receiving audio'),
    finishing:t('Memeriksa audio','Checking audio')
  }
  return 'Take '+live.take+'/'+Math.max(1,Math.ceil(job.total/100))+' · '+names[live.stage]
}
