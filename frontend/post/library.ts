import {api} from '../api'
import type {Asset} from './model'

// File imports do not create queue jobs. Notify other local studio tabs without
// transferring recordings or filenames through the browser channel.
const channel='kimvoice.post.assets'
export async function importAsset(file:File){
  const form=new FormData()
  form.set('file',file)
  const item=await api<Asset>('post/assets',form)
  if(typeof BroadcastChannel!=='undefined'){
    const bus=new BroadcastChannel(channel)
    bus.postMessage('import')
    bus.close()
  }
  return item
}

export function watchImports(refresh:()=>void){
  if(typeof BroadcastChannel==='undefined')return
  const bus=new BroadcastChannel(channel)
  bus.onmessage=refresh
  return ()=>bus.close()
}
