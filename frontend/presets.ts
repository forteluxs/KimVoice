import type {Project} from './model'

export type Preset=Pick<Project,'narration'|'curious_questions'|'contextual'|'natural'|'language'|'dictionary'|'pauses'|'steps'|'enhance'>

// Only copy voice settings. A legacy preset cannot replace the open script.
export function readPresets(raw:string|null):Record<string,Preset>{
  if(!raw)return {}
  try{
    const entries=JSON.parse(raw)
    if(!entries||typeof entries!=='object'||Array.isArray(entries))return {}
    const valid:Record<string,Preset>=Object.create(null)
    for(const [name,p] of Object.entries(entries as Record<string,Preset>)){
      if(!p||!p.dictionary||!p.pauses||!['id','en','ar','auto'].includes(p.language)||
        !Number.isInteger(p.steps)||p.steps<4||p.steps>64||typeof p.enhance!=='boolean')continue
      const {narration,curious_questions,contextual,natural,language,steps,enhance,pauses,dictionary}=p
      valid[name]={narration,curious_questions,contextual,language,steps,enhance,pauses,dictionary}
      if(typeof natural==='boolean')valid[name].natural=natural
    }
    return valid
  }catch{return {}}
}
