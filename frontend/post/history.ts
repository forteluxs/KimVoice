import {useState,useEffect} from 'react'
import {initial,type Draft} from './model'
const key='kimvoice.post.v1'
type Version={date:string,draft:Draft}
function read<T>(suffix:string,fallback:T):T{
  try{return JSON.parse(localStorage.getItem(key+suffix)||'null')??fallback}catch{return fallback}
}
export function useHistory(){
  const [draft,set]=useState(()=>read('',initial))
  const [past,back]=useState<Draft[]>([]),[future,forward]=useState<Draft[]>([])
  const [versions,save]=useState<Version[]>(()=>read('.versions',[]))
  const [error,warn]=useState(false)
  useEffect(()=>{
    try{
      localStorage.setItem(key,JSON.stringify(draft))
      localStorage.setItem(key+'.versions',JSON.stringify(versions))
      warn(false)
    }catch{warn(true)}
  },[draft,versions])
  return {draft,versions,error,
    change:(d:Draft)=>{back([...past.slice(-49),draft]);set(d);forward([])},
    undo:past.length?()=>{forward([draft,...future]);set(past[past.length-1]);back(past.slice(0,-1))}:undefined,
    redo:future.length?()=>{back([...past,draft]);set(future[0]);forward(future.slice(1))}:undefined,
    snapshot:()=>save([{date:new Date().toLocaleString(),draft},...versions].slice(0,20))}
}
