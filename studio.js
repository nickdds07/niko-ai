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
async function resources(){
  try{
    const data=await (await post("/performance",{})).json()
    document.querySelector("#cpuValue").textContent=data.cpu+"%"
    document.querySelector("#ramValue").textContent=data.ram+" MiB"
  }catch{
    for(const id of ["cpuValue","ramValue"]) document.getElementById(id).textContent="Unavailable"
  }
}
let refreshTimer
document.querySelector("#metricsButton").onclick=()=>{
  if(recording){
    recording.paused=true
    recording.listening=false
    if(recording.track)recording.track.enabled=false
  }
  renderTimes()
  metricsPanel.showModal()
  resources()
  refreshTimer=setInterval(resources,1600)
}
document.querySelector("#metricsClose").onclick=()=>metricsPanel.close()
metricsPanel.onclose=()=>{
  clearInterval(refreshTimer)
  if(recording?.paused){
    recording.paused=false
    if(!input.disabled&&!recording.transcribing)resumeListening(recording)
  }else autoWake()
}
