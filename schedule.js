const planner=document.querySelector("#schedulePanel")
const agenda=document.querySelector("#jobList")
const alarmBanner=document.querySelector("#dueAlert")
const scheduleStatus=document.querySelector("#scheduleStatus")
const scheduleForm=document.querySelector("#scheduleForm")
let scheduleVersion=0, previousJobs="", lastUpdate=0
const orbClock=document.querySelector("#orbClock")
let upcoming=[]
function updateCountdown(){
  const now=Date.now()/1000
  const next=upcoming.find(job=>job.due>now)
  orbClock.hidden=!next
  if(next){
    const left=Math.ceil(next.due-now)
    const pair=n=>String(n).padStart(2,"0")
    const hours=Math.floor(left/3600)
    const label=next.kind==="timer"?"Timer":next.label
    const value=(hours>=24?Math.floor(hours/24)+"d ":"")+(hours?pair(hours%24)+":":"")+pair(Math.floor(left/60)%60)+":"+pair(left%60)
    if(orbClock.firstElementChild.textContent!==label) orbClock.firstElementChild.textContent=label
    orbClock.lastElementChild.textContent=value
  }
  for(const node of agenda.querySelectorAll("[data-due]")){
    const seconds=Math.max(0,Math.ceil(+node.dataset.due-Date.now()/1000))
    node.textContent=Math.floor(seconds/3600)+":"+String(Math.floor(seconds/60)%60).padStart(2,"0")+":"+String(seconds%60).padStart(2,"0")+" left"
  }
}
async function refreshSchedule(data={}){
  const version=++scheduleVersion
  try{
    const jobs=await (await post("/schedule",data)).json()
    if(version!==scheduleVersion) return
    lastUpdate=Date.now()
    const key=JSON.stringify(jobs)
    if(previousJobs===key) return
    previousJobs=key
    upcoming=jobs.filter(j=>!j.status && ["timer","reminder"].includes(j.kind)).sort((a,b)=>a.due-b.due)
    const due=jobs.filter(j=>j.status)
    alarmBanner.hidden=!due.length
    alarmBanner.textContent=due.length ? due[0].label+" \u00b7 "+due[0].status+" \u00b7 View schedule" : ""
    agenda.replaceChildren()
    if(!jobs.length) agenda.textContent="Nothing scheduled yet."
    for(const j of jobs){
      const row=document.createElement("article")
      function control(text,op){
        const b=document.createElement("button")
        b.textContent=text
        b.onclick=()=>{scheduleStatus.textContent="";refreshSchedule({op,id:j.id})}
        row.append(b)
      }
      control(j.status?"Dismiss":"Cancel","remove")
      if(j.status && j.kind!=="task") control("Snooze 5 min","snooze")
      const label=document.createElement("span"),time=document.createElement("time")
      label.textContent=j.label
      time.textContent=new Date(j.due*1000).toLocaleString(undefined,{weekday:"short",month:"short",day:"numeric",hour:"numeric",minute:"2-digit"})+(j.repeat?" \u00b7 "+j.repeat:"")
      if(j.kind==="timer" && !j.status) time.dataset.due=j.due
      if(j.status) row.className="due"
      row.append(j.status||j.kind.toUpperCase(),label,time)
      agenda.append(row)
    }
    updateCountdown()
  }catch{
    if(planner.open) scheduleStatus.textContent="NIKO is offline. Check that the server is running."
  }
}
function openSchedule(){
  if(recording){
    recording.paused=true
    recording.listening=false
    if(recording.track) recording.track.enabled=false
  }
  scheduleStatus.textContent=""
  planner.showModal()
  refreshSchedule()
}
document.querySelector("#scheduleButton").onclick=alarmBanner.onclick=openSchedule
document.querySelector("#scheduleDone").onclick=()=>planner.close()
planner.onclose=()=>{
  if(recording?.paused){
    recording.paused=false
    if(!input.disabled && !recording.transcribing) resumeListening(recording)
  }else autoWake()
}
scheduleForm.onsubmit=async e=>{
  e.preventDefault()
  const field=scheduleForm.querySelector("input")
  const command=field.value.trim()
  if(!command || field.disabled) return
  field.disabled=true
  try{
    const response=await (await post("/schedule",{command})).json()
    scheduleStatus.textContent=response.answer
    field.value=""
    await refreshSchedule()
  }catch{scheduleStatus.textContent="Check the schedule before trying again."}
  finally{field.disabled=false;field.focus()}
}
setInterval(()=>{
  updateCountdown()
  if(!document.hidden && Date.now()-lastUpdate>=950) refreshSchedule()
},1000)
refreshSchedule()
