const toolsToggle=document.querySelector("#toolsToggle")
const toolsList=document.querySelector("#toolsList")
const metricsPanel=document.querySelector("#metrics")
function setTools(open){
  toolsList.hidden=!open
  toolsToggle.setAttribute("aria-expanded",String(open))
}
toolsToggle.onclick=()=>setTools(toolsList.hidden)
document.addEventListener("click",e=>{if(!toolsToggle.contains(e.target)) setTools(false)})
document.addEventListener("focusin",e=>{
  if(!toolsToggle.contains(e.target)&&!toolsList.contains(e.target)) setTools(false)
})
document.addEventListener("keydown",e=>{
  if(e.key==="Escape" && !toolsList.hidden){
    e.stopImmediatePropagation()
    setTools(false)
    toolsToggle.focus()
  }
},true)
const latency=[]
function recordTime(ms){
  latency.push(Math.round(ms))
  if(latency.length>20)latency.shift()
  renderTimes()
}
function renderTimes(){
  const el=document.querySelector("#timings")
  el.replaceChildren()
  if(latency.length){
    document.querySelector("#lastMs").textContent=latency.at(-1)+" ms"
    document.querySelector("#avgMs").textContent=Math.round(latency.reduce((a,b)=>a+b)/latency.length)+" ms"
    for(const value of latency){
      const bar=document.createElement("i")
      bar.style.height=Math.max(4,100*value/Math.max(1,...latency))+"%"
      bar.title=value+" ms"
      el.append(bar)
    }
  }
  document.querySelector("#metricCount").textContent=latency.length ? "Recent replies measured: "+latency.length : "Ask a question to measure reply time."
}
const metricNode=id=>document.getElementById(id)
const series=[
  ["cpu","CPU","%","#68e1ff"],["ram","Memory","%","#b4a3ff"],
  ["gpu","GPU","%","#68e7bd"],["temp","GPU temperature","°C","#ffc783"]
]
let latest, sortMetric="cpu", epoch=0, refreshTimer
function showLeaders(){
  for(const key of ["cpu","ram"]) metricNode(key==="cpu"?"sortCpu":"sortRam").setAttribute("aria-pressed",String(key===sortMetric))
  const rows=latest?.[sortMetric+"Apps"]||[]
  metricNode("leaders").replaceChildren(...rows.map(app=>{
    const row=document.createElement("div")
    for(const value of [app.name,app.cpu+"%",app.ram+" MiB"]){
      const field=document.createElement("span")
      field.textContent=value
      row.append(field)
    }
    return row
  }))
}
metricNode("sortCpu").onclick=()=>{sortMetric="cpu";showLeaders()}
metricNode("sortRam").onclick=()=>{sortMetric="ram";showLeaders()}
async function resources(run){
  try{
    const data=await (await post("/system-health",{})).json()
    if(run!==epoch)return
    latest=data
    metricNode("cpuValue").textContent=data.worker+"%"
    metricNode("ramValue").textContent=data.rss+" MiB"
    metricNode("sensor").textContent="Live  /  "+data.used+" of "+data.total+" GiB RAM in use  /  Rolling history (up to 30 readings)"
    metricNode("gpuNote").textContent=data.name+(data.video!=null && data.capacity ? "  /  "+data.video+" of "+data.capacity+" MiB VRAM":"")
    for(const [key,label,unit] of series){
      const card=metricNode("chart-"+key)
      const value=data[key]
      card.querySelector("strong").textContent=value==null?"Unavailable":value+unit
      if(value==null)card.values=[]
      else card.values=[...card.values,value].slice(-30)
      const points=card.values.map((v,i)=>[card.values.length===1?288:2+286*i/(card.values.length-1),40-Math.min(100,v)*.38])
      const path=points.length?"M"+points.map(p=>p.join(",")).join(" L"):""
      card.querySelector("path").setAttribute("d",path)
      card.querySelector(".area").setAttribute("d",points.length>1?path+" L288,42 L2,42 Z":"")
      card.querySelector("circle").setAttribute("cy",points.at(-1)?.[1]??-10)
    }
    showLeaders()
  }catch{
    if(run!==epoch)return
    metricNode("sensor").textContent="Live readings unavailable. Retrying..."
    metricNode("gpuNote").textContent=""
    latest=null
    showLeaders()
    for(const el of metricsPanel.querySelectorAll("#charts strong,#cpuValue,#ramValue"))el.textContent="Unavailable"
  }
  if(run===epoch) refreshTimer=setTimeout(()=>resources(run),1200)
}
function openMetrics(){
  if(recording){
    recording.paused=true
    recording.listening=false
    if(recording.track)recording.track.enabled=false
  }
  metricNode("charts").replaceChildren(...series.map(([key,label,unit,color])=>{
    const card=document.createElement("article")
    card.id="chart-"+key
    card.values=[]
    card.style.setProperty("--ink",color)
    card.innerHTML=label+'<strong>...</strong><svg aria-hidden="true" viewBox="0 0 290 42" preserveAspectRatio="none"><path stroke="currentColor" stroke-width="2" fill="none"/><path class="area" fill="currentColor" opacity=".11"/><circle cx="288" cy="-10" r="3" fill="currentColor"/></svg>'
    return card
  }))
  renderTimes()
  metricsPanel.showModal()
  resources(++epoch)
}
metricNode("metricsButton").onclick=openMetrics
metricNode("metricsClose").onclick=()=>metricsPanel.close()
metricsPanel.onclose=()=>{
  epoch++
  clearTimeout(refreshTimer)
  latest=null
  showLeaders()
  for(const id of ["gpuNote","sensor","ramValue","cpuValue"])metricNode(id).textContent=""
  if(recording?.paused){
    recording.paused=false
    if(!input.disabled&&!recording.transcribing)resumeListening(recording)
  }else autoWake()
}

// The server validates and executes only recognized actions.
;(()=>{
  const get=metricNode, panel=get("routinePanel"), list=get("routineList")
  const editor=get("routineEditor"), status=get("routineStatus"), create=get("newRoutine")
  const name=get("routineName"), steps=get("routineSteps")
  let busy=false,items={}
  function edit(title=null){
    editor.hidden=title===null
    get("playlistPanel").hidden=list.hidden=create.hidden=!editor.hidden
    status.textContent=""
    if(editor.hidden)return
    name.value=title
    name.readOnly=!!title
    steps.value=items[title]||""
    ;(title?steps:name).focus()
  }
  function button(parent,label,action,cls=""){
    const b=document.createElement("button")
    b.textContent=label
    b.className=cls
    b.onclick=action
    parent.append(b)
  }
  function draw(){
    list.replaceChildren()
    for(const [title,commands] of Object.entries(items)){
      const card=document.createElement("article")
      const h=document.createElement("h3"), cue=document.createElement("p"), lines=document.createElement("ol")
      h.textContent=title
      cue.textContent='Say "Run my '+title+' routine"'
      for(const line of commands.split(/\s*[,;\n]\s*(?:(?:and then|then|and)\s+)?|\s+(?:and then|and(?!\s+(?:\d+|[a-z]+(?: [a-z]+)?) (?:seconds?|minutes?|hours?)\b)|then)\s+/i)){
        const li=document.createElement("li")
        li.textContent=line
        lines.append(li)
      }
      card.append(h,cue,lines)
      button(card,"Run",()=>send("run",title),"run")
      button(card,"Edit",()=>edit(title))
      button(card,"Delete",e=>{
        const b=e.currentTarget
        if(b.textContent==="Delete routine")return send("delete",title)
        b.textContent="Delete routine"
        setTimeout(()=>b.textContent="Delete",3500)
      },"remove")
      list.append(card)
    }
    if(!list.childElementCount)list.textContent="No routines saved yet."
  }
  async function send(op,title="",commands=""){
    if(busy)return
    busy=true
    status.textContent=op==="run"?"Running "+title+"...":""
    for(const b of panel.querySelectorAll("button:not(#routineClose)"))b.disabled=true
    try{
      if(op==="run"){
        if(input.disabled||source){status.textContent="Wait for the current reply to finish.";return}
        audio ||= new AudioContext()
        await audio.resume()
      }
      const data=await (await post("/routines",{op,name:title,steps:commands,narrate:true,link:op==="playlist"?get("playlistLink").value:undefined})).json()
      if(data.ticket){
        const turn=++playbackId
        input.disabled=button.disabled=true
        try{await narrateRoutine(data,recording,turn,null,status)}
        finally{if(turn===playbackId)reset()}
        return
      }
      if(data.error){status.textContent=data.error;return}
      if(data.items){items=data.items;edit();draw()}
      if(op==="playlist"){get("playlistLink").value="";get("playlistPanel").open=false}
      if(op==="run")await refreshSchedule()
      status.textContent=data.answer||({playlist:"Workout playlist saved.",save:"Routine saved.",delete:"Routine removed."}[op]||"")
    }catch{status.textContent="Connection lost. Check your schedule before retrying."}
    finally{
      busy=false
      for(const b of panel.querySelectorAll("button"))b.disabled=false
    }
  }
  for(const action of ["Open VS Code","Open workout playlist","Open Spotify","Close Spotify","Open Downloads","Lower volume","Raise volume","Check CPU usage","Set a timer for 25 minutes","Show my reminders"]){
    button(get("stepChoices"),action,()=>{
      steps.value=[steps.value.trim(),action].filter(Boolean).join("\n")
      steps.focus()
    })
  }
  get("routinesButton").onclick=()=>{
    if(recording){
      recording.paused=true
      recording.listening=false
      if(recording.track)recording.track.enabled=false
    }
    panel.showModal()
    if(!busy){edit();send("list")}
  }
  get("routineClose").onclick=()=>panel.close()
  panel.onclose=()=>{
    if(recording?.paused){
      recording.paused=false
      if(!input.disabled&&!recording.transcribing)resumeListening(recording)
    }else autoWake()
  }
  get("playlistSave").onclick=()=>send("playlist")
  create.onclick=()=>edit("")
  get("cancelRoutine").onclick=()=>edit()
  get("saveRoutine").onclick=()=>{
    if(!name.readOnly && Object.hasOwn(items,name.value.trim().toLowerCase())){
      status.textContent="That name already exists. Edit the saved routine or choose another name."
      return
    }
    send("save",name.value,steps.value)
  }
})()
