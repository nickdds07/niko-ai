const settingsPanel=document.querySelector("#settingsPanel")
const settingsNote=document.querySelector("#settingsNote")
const rateSlider=document.querySelector("#rate")
const sampleVoice=document.querySelector("#sampleVoice")
const palettes={
  Ocean:["#006fff","#009dff","#0057ff","#0cdfff","#049cff","#48fffb","#21cfff","#acffff","#59eeff","#337aff"],
  Mint:["#00c594","#04dfa9","#008578","#28fbd3","#03c28d","#79ffdf","#51f7be","#cafaea","#8affde","#00c1aa"],
  Violet:["#6a40ff","#952eff","#6f28e1","#b493ff","#9045ff","#f4a6ff","#cd99ff","#fff1ff","#e5b4ff","#926fff"],
  Rose:["#ef1371","#ff4893","#dd1686","#ff90b9","#ff397c","#ffc0d5","#ffa0de","#fff1f6","#ffacc7","#eb578d"],
  Amber:["#da6016","#ff930d","#dd5900","#ffd889","#fe831c","#ffe982","#ffcb47","#fff5cc","#ffe3a1","#ff8542"],
  Ice:["#769ab9","#85b6ea","#578ec1","#f1fbff","#9bbfdb","#ffffff","#cff6ff","#ffffff","#e3fcff","#97bcf5"]
}
const defaults={tone:"Upbeat",length:"Balanced",rate:100,glow:"Ocean"}
const preferences={...defaults}
const settingsKey="niko.settings.v1"
const groups=[...settingsPanel.querySelectorAll("[data-group]")]
try{
  const saved=JSON.parse(localStorage.getItem(settingsKey))
  if(saved){
    if(Object.hasOwn(palettes,saved.glow)) preferences.glow=saved.glow
    if(Number.isInteger(saved.rate)&&saved.rate>=80&&saved.rate<=120) preferences.rate=saved.rate
    for(const group of groups){
      const key=group.dataset.group
      if([...group.children].some(b=>b.textContent===saved[key])) preferences[key]=saved[key]
    }
  }
}catch{settingsNote.textContent="Using defaults. Saved settings were unavailable."}
const colorRow=document.querySelector("#colors")
for(const [name,colors] of Object.entries(palettes)){
  const button=document.createElement("button")
  button.title=name
  button.setAttribute("aria-label",name)
  button.style.setProperty("--swatch",colors[4])
  button.onclick=()=>updateSettings({glow:name})
  colorRow.append(button)
}
for(const group of groups){
  for(const b of group.children) b.onclick=()=>updateSettings({[group.dataset.group]:b.textContent})
}
function drawSettings(){
  rateSlider.value=preferences.rate
  document.querySelector("#rateText").textContent=preferences.rate+"%"
  for(const b of colorRow.children) b.setAttribute("aria-pressed",String(b.title===preferences.glow))
  for(const group of groups){
    for(const b of group.children) b.setAttribute("aria-pressed",String(b.textContent===preferences[group.dataset.group]))
  }
}
let previewNode=null,previewId=0
function stopPreview(){
  previewId++
  if(previewNode) previewNode.stop()
  previewNode=null
  sampleVoice.textContent="Preview"
}
function updateSettings(change){
  stopPreview()
  Object.assign(preferences,change)
  drawSettings()
  try{localStorage.setItem(settingsKey,JSON.stringify(preferences))}
  catch{settingsNote.textContent="Settings apply only until this page closes."}
}
rateSlider.oninput=()=>updateSettings({rate:Number(rateSlider.value)})
const micLevel={floor:10**(-35/20)}
;(()=>{
  const slider=document.querySelector("#sensitivity")
  const label=document.querySelector("#sensitivityText")
  const status=document.querySelector("#micSave")
  let seq=0, saved=-35, queue=Promise.resolve()
  function draw(db){
    slider.value=-db
    document.querySelector("#meterMark").style.left=((80+db)/80*100)+"%"
    label.textContent=db+" dBFS"
    slider.setAttribute("aria-valuetext",db+" dBFS")
    micLevel.floor=10**(db/20)
  }
  function sync(db){
    const id=++seq
    if(db!==undefined){draw(db);status.textContent="Saving..."}
    queue=queue.then(async()=>{
      const res=await fetch("/sensitivity",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({threshold:db}),keepalive:true})
      if(!res.ok)throw Error()
      saved=(await res.json()).threshold
      if(id!==seq)return
      draw(saved)
      slider.disabled=false
      status.textContent=db===undefined?"":"Saved"
    }).catch(()=>{
      if(id!==seq)return
      draw(saved)
      slider.disabled=false
      status.textContent=db===undefined?"Could not load":"Not saved"
    })
  }
  slider.oninput=()=>{draw(-Number(slider.value));status.textContent=""}
  slider.onchange=()=>sync(-Number(slider.value))
  document.querySelector("#resetSensitivity").onclick=()=>sync(-35)
  document.querySelector("#restore").onclick=()=>{updateSettings(defaults);sync(-35)}
  sync()
})()
document.querySelector("#settingsButton").onclick=()=>{
  if(recording){
    recording.paused=true
    recording.listening=false
    if(recording.track) recording.track.enabled=false
  }
  sampleVoice.disabled=input.disabled
  settingsPanel.showModal()
  const state=document.querySelector("#desktopState")
  const backgroundState=document.querySelector("#voiceState")
  backgroundState.textContent=""
  state.textContent="Checking desktop status..."
  post("/desktop-status",{}).then(response=>response.json()).then(status=>{
    backgroundState.textContent=status.background?.enabled ? "Background voice on / Paused here" : "Background voice off"
    const startup=status.startup===null ? "unknown" : status.startup ? "on" : "off"
    state.textContent=(status.tray ? "Tray active" : "Tray unavailable")+" / Start at sign-in "+startup
  }).catch(()=>{state.textContent="Desktop status unavailable"})
}
sampleVoice.onclick=async()=>{
  if(sampleVoice.textContent!=="Preview"){stopPreview();return}
  const id=++previewId
  sampleVoice.textContent="Stop"
  try{
    audio ||= new AudioContext()
    await audio.resume()
    const {clip,error}=await synthesise({Calm:"I'm here when you're ready.",Upbeat:"Hi! What can I help you with today?",Energetic:"Let's get started! What are we building today?"}[preferences.tone])
    if(id!==previewId) return
    if(error) throw error
    previewNode=audio.createBufferSource()
    previewNode.buffer=clip
    previewNode.connect(audio.destination)
    previewNode.onended=()=>{if(id===previewId){previewNode=null;sampleVoice.textContent="Preview"}}
    previewNode.start()
  }catch{
    if(id===previewId){stopPreview();settingsNote.textContent="Voice preview unavailable. Check the server."}
  }
}
document.querySelector("#settingsDone").onclick=()=>settingsPanel.close()
settingsPanel.onclose=()=>{
  stopPreview()
  if(recording?.paused){
    recording.paused=false
    if(!input.disabled && !recording.transcribing) resumeListening(recording)
  }else autoWake()
}
drawSettings()

;(()=>{
  const test=document.querySelector("#meterTest"),bar=document.querySelector("#meterFill")
  const label=document.querySelector("#meterValue")
  let stream,ctx,frame,version=0
  function closeMeter(){
    version++
    cancelAnimationFrame(frame)
    stream?.getTracks().forEach(t=>t.stop())
    stream=null
    ctx?.close()
    ctx=null
    bar.style.width="0"
    test.textContent="Test mic"
    label.textContent="Off"
  }
  settingsPanel.addEventListener("close",closeMeter)
  window.addEventListener("pagehide",closeMeter)
  document.addEventListener("visibilitychange",()=>{if(document.hidden)closeMeter()})
  test.onclick=async()=>{
    if(test.textContent==="Stop test"){closeMeter();return}
    const id=++version
    test.textContent="Stop test"
    try{
      const source=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}})
      if(version!==id){source.getTracks().forEach(t=>t.stop());return}
      stream=source
      ctx=new AudioContext()
      const meter=ctx.createAnalyser()
      ctx.createMediaStreamSource(stream).connect(meter)
      const data=new Float32Array(meter.fftSize)
      const tick=()=>{
        if(id!==version)return
        meter.getFloatTimeDomainData(data)
        let power=0
        for(const n of data)power+=n*n
        const db=Math.max(-80,Math.min(0,Math.round(10*Math.log10(power/data.length))))
        label.textContent=db+" dBFS"
        bar.style.width=(80+db)/80*100+"%"
        frame=requestAnimationFrame(tick)
      }
      tick()
    }catch{if(id===version){closeMeter();label.textContent="Unavailable"}}
  }
})()
