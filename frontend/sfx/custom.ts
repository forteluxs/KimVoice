import type {Sound} from './plan'

// Only imported clips live in IndexedDB. The bundled catalogue stays read-only.
export async function custom(add?:Sound,remove?:string):Promise<Sound[]>{
  const db=await new Promise<IDBDatabase>((resolve,reject)=>{
    const req=indexedDB.open('kimvoice.effects',1)
    req.onupgradeneeded=()=>req.result.createObjectStore('clips',{keyPath:'id'})
    req.onsuccess=()=>resolve(req.result)
    req.onerror=()=>reject(req.error)
  })
  try{
    return await new Promise<Sound[]>((resolve,reject)=>{
      const tx=db.transaction('clips',add||remove?'readwrite':'readonly')
      const store=tx.objectStore('clips')
      if(add)store.add(add)
      if(remove)store.delete(remove)
      const all=store.getAll()
      tx.oncomplete=()=>resolve(all.result)
      tx.onabort=()=>reject(tx.error)
    })
  }finally{db.close()}
}
