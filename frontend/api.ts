import type {Render,Video} from './model'
import {toVideo} from './model'
export const root='/voice/api/'
export const media=(key:string,ext='wav')=>root+'files/'+key+'.'+ext

async function request<T>(url:string,body?:unknown,method=body===undefined?'GET':'POST',signal?:AbortSignal):Promise<T>{
  const headers=new Headers({'X-Studio':'1'})
  if(!(body instanceof FormData)) headers.set('Content-Type','application/json')
  const response=await fetch(url,{method,headers,signal,body:body instanceof FormData?body:JSON.stringify(body)})
  const data=await response.json()
  if(!response.ok){
    const detail=data.detail
    throw Error(Array.isArray(detail)?detail.map(e=>e.loc.slice(1).join('.')+' · '+e.msg).join('\n'):detail||response.statusText)
  }
  return data
}
export function api<T>(route:string,body?:unknown,method?:string,signal?:AbortSignal){
  return request<T>(root+route,body,method,signal)
}
export const health=()=>request<{video:string|null}>('/health')
const projects=root+'v1/video/projects'
export const videoList=()=>request<{id:string,title:string,archived:number}[]>(projects)
export const videoRead=(id:string)=>request<{spec:Video}>(projects+'/'+id)
export const videoPublish=(record:Render)=>request(root+'v1/video/publish/'+record.id,toVideo(record))
export const videoCreate=(record:Render)=>request(projects,toVideo(record))
