import type {Translate} from './model'

export function SpeechLanguages({arabic,t}:{arabic:boolean,t:Translate}){
  return <>
    <option value="id">Indonesia</option>
    <option value="en">English</option>
    {arabic&&<option value="ar">{t('Arab','Arabic')} · العربية</option>}
    <option value="auto">Auto</option>
  </>
}
