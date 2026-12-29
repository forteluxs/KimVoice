import {useState,useEffect,useRef} from 'react'
import {initial,type Draft} from './model'
import {addVersion,key,openDraft,readVersions,versionsKey,writeDraft} from './storage'

function read(){
  try{
    const raw=localStorage.getItem(key)
    return {raw,...openDraft(raw),history:readVersions(localStorage.getItem(versionsKey)),error:false}
  }catch{return {raw:null,draft:initial,damaged:false,history:readVersions(null),error:true}}
}

export function useHistory(){
  const [start]=useState(read)
  const [draft,set]=useState(start.draft)
  const [past,back]=useState<Draft[]>([]),[future,forward]=useState<Draft[]>([])
  const [history,save]=useState(start.history)
  const [damaged,damage]=useState(start.damaged)
  const [conflict,block]=useState(false)
  const base=useRef(start.raw)
  const gesture=useRef<'idle'|'start'|'editing'>('idle')
  const [pending,count]=useState(0)
  const [error,warn]=useState(start.error)
  // Serialize read/compare/write across tabs, including independent snapshot saves.
  function transact(action:()=>void){
    if(!navigator.locks){warn(true);return}
    count(n=>n+1)
    void navigator.locks.request(key,action).catch(()=>warn(true)).finally(()=>count(n=>n-1))
  }
  useEffect(()=>{
    function sync(e:StorageEvent){
      try{
        if(!e.key||e.key===versionsKey)save(readVersions(localStorage.getItem(versionsKey)))
        if(!e.key||e.key===key)block(localStorage.getItem(key)!==base.current)
      }catch{warn(true)}
    }
    window.addEventListener('storage',sync)
    return ()=>window.removeEventListener('storage',sync)
  },[])
  useEffect(()=>{
    if(!pending&&!error)return
    const guard=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=true}
    window.addEventListener('beforeunload',guard)
    return ()=>window.removeEventListener('beforeunload',guard)
  },[pending,error])
  function edit(next:Draft,repair=false){
    set(next)
    if(conflict||(damaged&&!repair))return
    transact(()=>{
      const raw=writeDraft(localStorage,base.current,next,repair)
      if(raw===undefined){block(true);return}
      base.current=raw;damage(false);warn(false)
    })
  }
  function reload(){
    transact(()=>{
      const latest=read()
      if(latest.error){warn(true);return}
      base.current=latest.raw
      back([]);forward([]);set(latest.draft);save(latest.history)
      block(false);damage(latest.damaged);warn(false)
    })
  }
  function snapshot(){
    transact(()=>{save({versions:addVersion(localStorage,draft),damaged:false});warn(false)})
  }
  return {draft,saving:pending>0,versions:history.versions,error,damaged,conflict,reload,snapshot,
    historyDamaged:history.damaged,raw:base.current,
    recover:(next:Draft)=>{back([]);forward([]);edit(next,true)},
    begin:()=>{gesture.current='start'},
    finish:()=>{gesture.current='idle'},
    change:(d:Draft)=>{
      if(gesture.current!=='editing')back([...past.slice(-49),draft])
      if(gesture.current==='start')gesture.current='editing'
      edit(d);forward([])
    },
    undo:past.length?()=>{forward([draft,...future]);edit(past[past.length-1]);back(past.slice(0,-1))}:undefined,
    redo:future.length?()=>{back([...past,draft]);edit(future[0]);forward(future.slice(1))}:undefined}
}
