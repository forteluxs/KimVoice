(() => {
  const trigger=document.createElement('button')
  trigger.textContent='KimVoice · VO'
  document.querySelector('nav').append(trigger)
  const modal=document.createElement('dialog')
  modal.innerHTML=`<style>dialog [data-sync][hidden]{display:none}</style><form style="display:grid;gap:10px">
    <div class="bar"><h2>KimVoice · VO</h2><button type="button" data-close>×</button></div>
    <label>Proyek tersimpan / Saved project<select required name="project"></select></label>
    <label>Model<select name="model"></select></label>
    <label>Suara / Voice<select name="voice"></select></label>
    <label>Gaya / Style<select name="style"></select></label>
    <label>Bahasa / Language<select name="language"><option value="id">Indonesia</option><option value="en">English</option></select></label>
    <label>Tempo / Speed<input name="speed" type="number" min=".6" max="1.5" step=".01" value="1"></label>
    <label><input name="contextual" type="checkbox" checked> Jeda otomatis / Smart pauses</label>
    <div class="actions"><button type="submit" value="preview">Preview</button><button class="primary" type="submit" value="all">Generate VO</button></div>
    <p role="status"></p><audio hidden controls style="width:100%"></audio>
    <button type="button" data-sync hidden>Simpan audio &amp; timing / Save as revision</button>
  </form>`
  document.body.append(modal)
  const form=modal.querySelector('form'), el=form.elements, status=form.querySelector('p')
  const audio=form.querySelector('audio'), sync=form.querySelector('[data-sync]')
  const option=(input,title,value)=>input.add(new Option(title,value))
  for(const id of ['original','dakwah','storytelling','documentary','podcast','motivation','audiobook'])option(el.namedItem('style'),id,id)
  async function request(path,data){
    const res=await fetch('/kv/'+path,{method:data?'POST':'GET',headers:{'X-Studio':'1','Content-Type':'application/json'},body:JSON.stringify(data)})
    const result=await res.json()
    if(!res.ok)throw Error(typeof result.detail==='string'?result.detail:'Periksa layanan dan data / Check service and inputs')
    return result
  }
  let pending, running=false
  const warn=e=>status.textContent=e.message
  form.querySelector('[data-close]').onclick=()=>modal.close()
  modal.onclose=()=>audio.pause()
  trigger.onclick=async()=>{
    modal.showModal()
    if(running||pending)return
    try{
      status.textContent='…'
      const opts=await request('options')
      for(const input of [el.project,el.voice,el.model])input.replaceChildren()
      for(const item of opts.projects.filter(x=>!x.archived))option(el.project,item.title+' · r'+item.revision,item.id)
      for(const model of opts.models)option(el.model,model.id,model.id)
      option(el.voice,'Default','')
      for(const v of opts.voices)option(el.voice,v.name,v.id)
      el.model.onchange()
      status.textContent='Preview = cue 1'
    }catch(e){warn(e)}
  }
  el.model.onchange=()=>{
    const laras=el.model.value==='laras'
    if(laras){el.voice.value='';el.language.value='id'}
    el.voice.disabled=el.language.disabled=laras
  }
  form.oninput=()=>{if(!running){pending=null;sync.hidden=true;audio.pause();audio.hidden=true}}
  form.onsubmit=async e=>{
    e.preventDefault()
    if(running)return
    const preview=e.submitter?.value==='preview'
    const project=el.project.value
    running=true
    pending=null
    sync.hidden=audio.hidden=true
    audio.pause()
    const busy=flag=>form.querySelectorAll('select,input,button[type=submit]').forEach(x=>x.disabled=flag)
    busy(true)
    try{
      status.textContent='…'
      const job=await request('render',{project,preview,language:el.language.value,voice:el.voice.value||null,
        model:el.model.value,speed:Number(el.speed.value),style:el.namedItem('style').value,contextual:el.contextual.checked})
      while(true){
        const j=await request('jobs/'+job.job_id)
        status.textContent=j.status+' · '+j.progress+'/'+j.total
        if(j.status==='done')break
        if(['cancelled','failed'].includes(j.status))return
        await new Promise(resolve=>setTimeout(resolve,1000))
      }
      audio.src='/voice/api/files/'+job.job_id+'.wav'
      audio.hidden=false
      if(!preview){
        pending={project,job:job.job_id,revision:job.revision}
        sync.hidden=false
      }
    }catch(error){warn(error)}finally{running=false;busy(false);el.model.onchange()}
  }
  sync.onclick=async()=>{
    if(!pending)return
    sync.disabled=true
    try{
      const updated=await request('sync',pending)
      status.textContent='Tersimpan / Saved · r'+updated.revision+' · Buka ulang proyek / Reopen project'
      pending=null
      sync.hidden=true
    }catch(error){warn(error)}finally{sync.disabled=false}
  }
})()
