import {useEffect,useState} from 'react'
import {videoList,videoRead} from './api'
import {fromVideo,type Project,type ProjectRef,type Translate} from './model'

type Props={items:ProjectRef[],video:string|null,t:Translate,open:(p:Project)=>void,load:(item:ProjectRef)=>void}
export function Projects({items,video,t,open,load}:Props){
  const [videos,setVideos]=useState<Awaited<ReturnType<typeof videoList>>>([])
  const [status,setStatus]=useState<'idle'|'loading'|'ready'|'offline'>('idle')
  const [query,search]=useState('')
  const match=(title:string)=>title.toLowerCase().includes(query.trim().toLowerCase())
  async function connect(){
    setStatus('loading')
    try {
      setVideos((await videoList()).filter(v=>!v.archived))
      setStatus('ready')
    }catch{
      setVideos([])
      setStatus('offline')
    }
  }
  useEffect(()=>{if(video)void connect()},[video])
  return <>
    <header><h1 className="grow">{t('Proyek','Projects')}</h1>
      <input className="search" value={query} onChange={e=>search(e.target.value)}
        placeholder={t('Cari judul proyek…','Find a project…')}/></header>
    <div className="workspace">
      <section><h2>{t('Tersimpan di KimVoice','Saved in KimVoice')}</h2>
        {!items.length&&<p>{t('Simpan naskah pertama dari editor.','Save your first script in the editor.')}</p>}
        {items.length>0&&!items.some(i=>match(i.title))&&<p>{t('Tidak ada hasil.','No matches.')}</p>}
        {items.filter(i=>match(i.title)).map(item=><article key={item.id} className="row">
          <b className="grow">{item.title}</b><small>v{item.revision}</small>
          <button onClick={()=>load(item)}>{t('Buka','Open')}</button>
        </article>)}
      </section>
      {video&&<aside className="panel"><h2>KimvidGen</h2>
        {status==='loading'&&<p>{t('Menghubungkan…','Connecting…')}</p>}
        {status==='offline'&&<><p>{t('KimvidGen sedang offline. Semua proyek KimVoice tetap bisa dibuka.','KimvidGen is offline. Your local voice projects are still available.')}</p>
          <button onClick={connect}>{t('Coba lagi','Retry')}</button></>}
        {status==='ready'&&<p>{t('Impor salinan naskah dan storyboard.','Import a copy of the script and storyboard.')}</p>}
        {videos.filter(v=>match(v.title)).map(v=><button key={v.id} onClick={async()=>open(fromVideo((await videoRead(v.id)).spec))}>↓ {v.title}</button>)}
      </aside>}
    </div>
  </>
}
