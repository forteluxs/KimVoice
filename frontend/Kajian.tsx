import {useState} from 'react'
import {api,root} from './api'
import {clip,openPassage,synced,type TimedLine,type Hit,type Verse} from './kajian'
import type {Translate} from './model'
import type {Cue} from './Captions'

type Props={id:string,t:Translate,lines:TimedLine[],hits:Hit[],seek:(c:Cue,end:number)=>void,
  change:(rows:Record<number,TimedLine>)=>void,busy:boolean}

export function Kajian({id,t,lines,hits,seek,change,busy}:Props){
  const [index,select]=useState(0),[position,focus]=useState(0)
  const [query,search]=useState(''),[results,show]=useState<Verse[]>([])
  const [error,fail]=useState(''),[loading,lock]=useState(false)
  const [last,setLast]=useState(0),[lang,language]=useState<'id'|'en'>('id')
  const [page,turn]=useState(0)
  const line=lines[index],words=synced(line),word=words[position]
  function jump(i:number){
    select(i);focus(0);setLast(i);fail('')
  }
  async function run(f:()=>Promise<void>){
    lock(true);fail('')
    try{await f()}catch(e){fail(String(e))}finally{lock(false)}
  }
  function lookup(q:string){
    search(q);show([])
    void run(async()=>{
      const rows=await api<Verse[]>('transcripts/verses',{q:q.trim()})
      show(rows)
      if(!rows.length)fail(t('Tidak ditemukan. Coba nomor surah dan ayat.','No results. Try a chapter and verse number.'))
    })
  }
  function locate(h:Hit,ref:string){
    let n=0
    const i=lines.findIndex(row=>{
      n+=row.words!.length
      return n>h.first
    })
    if(i<0)return
    jump(i);lookup(ref)
    let j=i
    while(j+1<lines.length&&n<h.first+h.count)n+=lines[++j].words!.length
    setLast(j)
    const end=lines[j].end
    seek(lines[i],end)
  }
  function apply(v:Verse){
    const parts=v.arabic.trim().split(/\s+/)
    const patch:Record<number,TimedLine>={}
    let start=position
    for(let i=index;parts.length&&i<lines.length;i++){
      const tokens=synced(lines[i]).map(w=>w.text)
      if(!tokens.length)break
      const take=parts.splice(0,tokens.length-start)
      tokens.splice(start,take.length,...take)
      patch[i]={...lines[i],text:tokens.join(' ')}
      start=0
    }
    if(parts.length)return fail(t('Jumlah kata tidak cukup.','Not enough aligned words.'))
    if(confirm(t('Ganti teks mulai dari kata terpilih? Periksa kecocokan bacaan dan waktunya.','Replace text from the selected word? Verify the recitation and timing.')+' '+v.ref+'\n'+Object.values(patch).map(p=>p.text).join(' ')))change(patch)
  }
  const passage=clip(lines,index,last)
  async function motion(){
    if(!passage)return
    const {start,end,cues}=passage
    const response=await fetch(root+'transcripts/'+id+'/clip.wav?start='+start+'&end='+end)
    if(!response.ok)throw Error(t('Periksa durasi dan audio sumber.','Check duration and source audio.'))
    openPassage({file:new File([await response.blob()],'Kajian.wav',{type:'audio/wav'}),cues})
  }
  return <fieldset className="kajian" disabled={busy||loading}>
    <legend>Kajian Studio</legend>
    <div className="row">
      <button aria-label={t('Segmen sebelumnya','Previous segment')} disabled={!index} onClick={()=>jump(index-1)}>←</button>
      <label>{t('Segmen','Segment')} <input type="number" min={1} max={lines.length} value={index+1}
        onChange={e=>{const n=e.target.valueAsNumber;if(Number.isInteger(n)&&lines[n-1])jump(n-1)}}/></label>
      / {lines.length}
      <button aria-label={t('Segmen berikutnya','Next segment')} disabled={index+1===lines.length} onClick={()=>jump(index+1)}>→</button>
      <button onClick={()=>seek(line,line.end)}>▶ {t('Dengarkan','Listen')}</button>
    </div>
    <p dir="auto">{words.map((w,i)=><button key={i} aria-pressed={i===position} className={i===position?'active':''}
      style={{textDecoration:w.confidence<.65?'underline dotted':undefined,margin:2,fontSize:'1.1em'}}
      onClick={()=>{focus(i);seek(w,w.end)}}>{w.text}</button>)}</p>
    {word?<form key={index+'-'+position+'-'+word.text+'-'+word.start+'-'+word.end} onSubmit={e=>{
      e.preventDefault()
      const data=new FormData(e.currentTarget)
      const text=String(data.get('word')).trim(),start=Number(data.get('start')),end=Number(data.get('end'))
      if(!text||/\s/.test(text)||start>=end)return fail(t('Periksa kata dan waktu.','Check the word and timing.'))
      const adjusted=words.map((w,i)=>i===position?{...w,text,start,end}:w)
      change({[index]:{...line,text:adjusted.map(w=>w.text).join(' '),timing:adjusted.map(w=>[w.start,w.end])}})
      fail('')
    }}>
      <small>{word.lang.toUpperCase()} · {t('Skor ASR asli','Original ASR score')} {Math.round(word.confidence*100)}% · {t('Garis titik jika di bawah 65%','Dotted below 65%')}</small>
      <div className="row">
        <label>{t('Kata','Word')}<input name="word" required maxLength={150} dir="auto" defaultValue={word.text}/></label>
        <label>{t('Mulai','Start')} · ms<input name="start" type="number" required min={words[position-1]?.end??line.start} max={line.end-1} defaultValue={word.start}/></label>
        <label>{t('Akhir','End')} · ms<input name="end" type="number" required min={line.start+1} max={words[position+1]?.start??line.end} defaultValue={word.end}/></label>
        <button>{t('Terapkan','Apply')}</button>
      </div>
    </form>:<p>{t('Jumlah kata berubah. Pulihkan jumlah kata untuk menyunting waktu.','Word count changed. Restore the count to edit timing.')}</p>}
    <details open={hits.length>0}>
      <summary>{t('Cari ayat · kecocokan audio asli','Verse search · original matches')} ({hits.length})</summary>
      <div className="row">
        {hits.slice(page*10,page*10+10).map(h=>h.refs.map(ref=><button key={h.first+ref} onClick={()=>locate(h,ref)}>▶ {ref}</button>))}
        {page>0&&<button onClick={()=>turn(page-1)}>←</button>}
        {(page+1)*10<hits.length&&<button onClick={()=>turn(page+1)}>→</button>}
      </div>
      <form className="row" onSubmit={e=>{e.preventDefault();lookup(query)}}>
        <input aria-label={t('Cari ayat','Search verses')} placeholder="1:1 · الحمد · Allah" value={query} maxLength={300} onChange={e=>search(e.target.value)}/>
        <button disabled={!query.trim()}>{t('Cari','Search')}</button>
        <select aria-label={t('Terjemahan','Translation')} value={lang} onChange={e=>language(e.target.value as 'id'|'en')}>
          <option value="id">Indonesia</option><option value="en">English</option>
        </select>
      </form>
      <small><a href="https://tanzil.net" target="_blank" rel="noreferrer">Tanzil Project © 2007–2026 · Simple 1.1</a> · <a href="https://quranenc.com" target="_blank" rel="noreferrer">QuranEnc.com · {lang==='id'?'Kemenag RI 1.0.1':'Saheeh International 1.1.2'}</a></small>
      <div style={{maxHeight:330,overflow:'auto'}}>{results.map(v=><article key={v.ref}>
        <p lang="ar" dir="rtl" style={{fontSize:'1.5rem',lineHeight:2}}>{v.arabic}</p>
        <p>{v.ref} · {v[lang]}</p>
        <button disabled={!word} onClick={()=>apply(v)}>{t('Tinjau penggantian dari kata terpilih','Review replacement from selected word')}</button>
      </article>)}</div>
    </details>
    <div className="row">
      <label>{t('Sampai segmen','Through segment')}<input type="number" min={index+1} max={lines.length} value={last+1}
        onChange={e=>{const n=e.target.valueAsNumber;if(Number.isInteger(n)&&n>index&&n<=lines.length)setLast(n-1)}}/></label>
      <button disabled={!passage} onClick={()=>run(motion)}>Motion Studio ↗</button>
      <small>{passage?((passage.end-passage.start)/1000).toFixed(2):'0.5–60'} s</small>
    </div>
    {loading&&<progress/>}
    {error&&<p role="alert">{error}</p>}
  </fieldset>
}
