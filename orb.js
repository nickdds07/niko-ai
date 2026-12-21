const canvas = document.querySelector("canvas"), ctx = canvas.getContext("2d",{alpha:false})
const button = document.querySelector("button[type=submit]"), title = document.querySelector("h1")
const caption = document.querySelector("p")
const form = document.querySelector("form"), input = document.querySelector("form input")
const commands = document.querySelector("#commands")
const actionsButton = document.querySelector("#actions")
const webButton = document.querySelector("#web"), webPanel = document.querySelector("#webPanel")
const autoSearch = document.querySelector("#automatic"), sources = document.querySelector("#sources")
const results = document.querySelector("#results")
autoSearch.checked = localStorage.getItem("autoSearch")==="true"
function showWebMode(){
  webButton.setAttribute("aria-pressed",String(autoSearch.checked))
  webButton.textContent = autoSearch.checked ? "Web auto" : "Web"
}
showWebMode()
autoSearch.onchange = ()=>{
  localStorage.setItem("autoSearch",String(autoSearch.checked))
  showWebMode()
}
webButton.onclick = sources.onclick = ()=>{
  webPanel.showModal()
  if(recording?.track){
    recording.paused = true
    recording.track.enabled = false
    recording.listening = false
  }
}
document.querySelector("#webClose").onclick = ()=>webPanel.close()
webPanel.onclose = ()=>{
  if(recording?.paused){
    recording.paused=false
    if(!input.disabled && !recording.transcribing) resumeListening(recording)
  }
}
function showResults(items){
  results.replaceChildren()
  for(const item of items){
    if(!item.url.startsWith("https://")) continue
    const a=document.createElement("a"), detail=document.createElement("div")
    a.href=item.url
    a.rel="noopener noreferrer"
    a.target="_blank"
    a.textContent=item.name
    detail.textContent=item.excerpt
    results.append(a,detail)
  }
  sources.hidden=!items.length
  if(items.length) sources.textContent="Web result · "+items[0].name+" · View sources ("+items.length+")"
}
const citation = document.querySelector("#citation")
let menuSession = null, selected = ""
actionsButton.onclick = ()=>{
  if(input.disabled && !recording) return
  selected = ""
  menuSession = recording && !recording.waiting ? recording : null
  if(menuSession){
    menuSession.paused = true
    if(menuSession.track) menuSession.track.enabled = false
    menuSession.listening = false
    if(source){source.stop();reset()}
  }else if(recording) endTalk()
  document.querySelector("#actionHint").textContent = menuSession ?
    "Choose an action to run it and continue talking." :
    "Choose a command, then press Send. Spoken and sent commands run immediately."
  commands.showModal()
}
commands.onclick = event=>{
  if(event.target.tagName!=="BUTTON") return
  if(event.target.id!=="closeList") selected = event.target.textContent
  commands.close()
}
commands.onclose = ()=>{
  const r = menuSession
  menuSession = null
  if(r && recording===r){
    r.paused = false
    r.queued = selected
    if(r.track && !input.disabled && !r.transcribing) resumeListening(r)
  }else if(!r){
    if(selected) input.value = selected
    input.focus()
    autoWake()
  }
}
const messages = []
let weatherDay = null, pendingItem = null
let story = null
let turnContext=null, footballContext=null
function contextFor(question){
  const explicitReturn=/^(?:back to (?:football|the game|the broncos)|about the game)[, ]+/i.test(question)
  const recent=explicitReturn?footballContext:turnContext
  if(recent && Date.now()-recent.at<300000)return recent.value
  return null
}
const planButton=document.querySelector("#planButton"),planPanel=document.querySelector("#planPanel")
const planBody=document.querySelector("#planBody")
function displayGoal(step){
  if(!step.goal)return
  const {title,rows}=step.goal
  planButton.hidden=false
  planButton.textContent=title+" / View plan"
  document.querySelector("#planTitle").textContent=title
  planBody.replaceChildren()
  for(const [name,detail] of rows.length?rows:[["In progress",step.answer]]){
    const card=document.createElement("article"),heading=document.createElement("strong")
    heading.textContent=name
    card.append(heading,document.createTextNode(detail))
    planBody.append(card)
  }
  if(step.sources){
    showResults(step.sources)
    story={topic:step.topic,sources:step.sources,remaining:4}
  }
  if(step.context)turnContext={value:step.context,at:Date.now()}
}
planButton.onclick=()=>{
  if(recording){recording.paused=true;if(recording.track)recording.track.enabled=false}
  planPanel.showModal()
}
document.querySelector("#planDone").onclick=()=>planPanel.close()
planPanel.onclose=()=>{
  if(recording?.paused){
    recording.paused=false
    if(!input.disabled&&!recording.transcribing)resumeListening(recording)
  }else autoWake()
}
function forgetConversation(){
  conversations.fresh()
  planBody.replaceChildren()
  planButton.hidden=true
  turnContext=footballContext=null
  messages.length = 0
  pendingItem = weatherDay = story = null
  showResults([])
  citation.hidden = true
  citation.removeAttribute("href")
  citation.textContent = ""
}
function localRecall(question){
  const q = question.toLowerCase().replace(/[?!.]+$/,"").replace(/^niko[ ,]+/,"")
  if(/^(?:please )?(?:forget (?:this|our|the) conversation|clear (?:your |my |the )?(?:memory|conversation|chat)|start (?:over|a new conversation))$/.test(q)){
    forgetConversation()
    return {answer:readMemories().length ? "Conversation cleared. Saved memories are unchanged." : "I've cleared this conversation.",clear:true}
  }
  if(/^(?:(?:can|could|would) you )?(?:repeat that|say that again|repeat your last answer)(?: please)?$/.test(q)){
    const last=messages.at(-1)
    return {answer:last?.content || "Which part should I repeat?",...(story || {}),replay:true}
  }
  if(turnContext?.value.team && contextFor(question) && /^(?:what(?:'s| is) (?:the |your )?source|where did you (?:read|find|get|see) (?:that|it)(?: from)?|how do you know)$/.test(q)){
    const {refs,checked,value}=turnContext
    return {answer:refs.length?"I checked "+refs.map(item=>item.name).join(" and ")+". You can open the sources below.":"I couldn't verify that from a live source.",sources:refs,checked,context:value,replay:true}
  }
  if(!story) return null
  const {sources,topic} = story
  const [headline,stamp] = sources[0].excerpt.split(" \u00b7 ")
  if(/^(?:when (?:was|did) (?:that|it|this|the article|the story) (?:announced|happen|published|reported|come out)|how recent is (?:that|it))$/.test(q)){
    const caveat = /announced|happen/.test(q) ? " I can't confirm the event date from the headline alone." : ""
    return {answer:stamp ? sources[0].name+" published this on "+stamp+" local time."+caveat : "I couldn't verify the publication date.",sources,topic}
  }
  if(/^(?:what(?:'s| is) (?:the |your )?source|where did you (?:read|find|get|see) (?:that|it)(?: from)?|who reported (?:that|it))$/.test(q))
    return {answer:"That headline came from "+sources[0].name+".",sources,topic}
  if(/^(?:what (?:do|did) (?:the )?other sources say|(?:can you )?(?:compare|check) (?:the |your )?sources|is (?:that|it) confirmed|who else (?:reported|covered) (?:it|that))$/.test(q)){
    const second=sources[1]
    const answer=second ? "Another headline from "+second.name+" reads, "+second.excerpt.split(" \u00b7 ")[0]+". That alone doesn't confirm the first report." : "I only have one source for this story, so I can't confirm it independently."
    return {answer,sources,topic}
  }
  if(/^(?:what else|(?:give me |read |tell me )?(?:another|the next) (?:one|story|headline))$/.test(q)){
    if(sources.length<2) return {answer:"That's the last headline I found.",sources,topic}
    return {answer:sources[1].name+" reported "+sources[1].excerpt.split(" \u00b7 ")[0],sources:sources.slice(1),topic}
  }
  return null
}
let audio, meter, samples, source, energy = 0, radius
let playbackId = 0
function reset(){
  if(caption.classList.contains("revealing")) clearCaptionStyle()
  playbackId++
  source = null
  title.textContent = "Idle"
  button.textContent = "Send"
  button.disabled = input.disabled = false
  input.required = true
  updateMute()
  if(settingsPanel.open) sampleVoice.disabled=false
  if(memoryPanel.open) renderMemories()
  if(recording) resumeListening(recording)
  else {input.focus();queueMicrotask(autoWake)}
}
async function post(path, data){
  const response = await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)})
  if(!response.ok) throw Error(path)
  return response
}
form.onsubmit = async event => {
  event.preventDefault()
  if(recording?.waiting) endTalk()
  if(recording) return
  if(source){ source.stop(); reset(); return }
  ask(input.value.trim(),null)
}
function speechParts(answer){
  // Keep short phrases together, and split longer replies at natural pauses.
  if(answer.length<=42) return [answer]
  const parts = []
  for(const {segment} of new Intl.Segmenter("en",{granularity:"sentence"}).segment(answer)){
    const last = parts.length-1
    if(last>=0 && parts[last].length<14) parts[last]+=" "+segment.trim()
    else {
      const phrase=segment.trim()
      const pause=phrase.length>135 ? phrase.slice(0,108).match(/^.{42,}?[,:;]\s/) : null
      if(pause) parts.push(pause[0].trim(),phrase.slice(pause[0].length))
      else parts.push(phrase)
    }
  }
  return parts
}
async function synthesise(text){
  try{
    const response = await post("/voice",{text,rate:preferences.rate,tone:preferences.tone})
    const marks=JSON.parse(response.headers.get("X-Word-Ms") || "[]")
    return {marks,clip:await audio.decodeAudioData(await response.arrayBuffer())}
  }catch(error){return {error}}
}
async function narrateRoutine(step,session,turn,started=null,status=null){
  const current=()=>turn===playbackId && session===recording
  const advance=ticket=>post("/routines",{op:"advance",ticket}).then(r=>r.json())
  const abandon=ticket=>post("/routines",{op:"cancel",ticket}).catch(()=>{})
  const spoken=[]
  let pending
  try{
    while(current()){
      displayGoal(step)
      // Overlap read-only checks with speech. Never prefetch a side effect.
      pending=step.readOnly?advance(step.ticket).then(next=>{
        if(current()&&next.answer)next.ready=synthesise(speechParts(next.answer)[0])
        return next
      }).catch(()=>null):null
      for(const line of [...(step.result||"").split("\n"),step.answer]){
        if(!line)continue
        if(status)status.textContent=line
        caption.textContent=""
        caption.dataset.schedule=line
        title.textContent="Thinking"
        await playAnswer(line,session,turn,false,started,line===step.answer?step.ready:null)
        spoken.push(line)
        if(!current())return
        started=null
      }
      if(!step.ticket)return spoken.join("\n")
      const reply=await (pending||advance(step.ticket))
      pending=null
      if(!reply)throw Error("Goal unavailable")
      step=reply
      refreshSchedule()
    }
  }finally{
    if(pending)pending.then(next=>{if(next?.ticket)abandon(next.ticket)})
    if(step.ticket)abandon(step.ticket)
    if(step.goal&&!current()&&!planButton.hidden)planButton.textContent=step.goal.title+" / Stopped"
  }
}
async function ask(question,session,started=performance.now()){
  if(!question || (!session && button.disabled)) return
  if(screenRequest(question)){
    if(!session) input.value=""
    openScreen(question)
    return
  }
  actionsButton.disabled = !session
  button.disabled = input.disabled = true
  updateHint()
  talk.disabled = !session
  title.textContent = "Thinking"
  sources.hidden = true
  citation.hidden = true
  clearCaptionStyle()
  caption.textContent = question
  const turn = ++playbackId
  let answer
  try{
    audio ||= new AudioContext()
    await audio.resume()
    const user = {role:"user",content:question}
    const pendingDay=weatherDay, previousItem=pendingItem
    pendingItem=null
    weatherDay=null
    const recall = savedCommand(question) || localRecall(question)
    const response = recall ? Response.json(recall) : await post("/chat",{
      progressive:true,narrate:true,context:contextFor(question),tone:preferences.tone,length:preferences.length,pendingItem:previousItem,saved:readMemories(),weatherDay:pendingDay,newsTopic:story?.topic,web:autoSearch.checked,messages:[...messages,user]
    })
    if(session!==recording) return
    const webResult = response.headers.get("Content-Type")?.startsWith("application/json") ? await response.json() : null
    let prepared, first
    if(response.headers.get("Content-Type")?.startsWith("application/x-ndjson")){
      const reader=response.body.pipeThrough(new TextDecoderStream()).getReader()
      let buffer=""
      while(true){
        const part=await reader.read()
        if(turn!==playbackId || session!==recording){reader.cancel();return}
        if(part.done)break
        buffer+=part.value
        const lines=buffer.split("\n")
        buffer=lines.pop()
        for(const line of lines){
          const event=JSON.parse(line)
          if(event.lead && !prepared){
            first=speechParts(event.lead)[0]
            prepared=synthesise(first)
          }
          if(event.answer)answer=event.answer
        }
      }
      if(!answer)throw Error("Incomplete chat")
      if(first!==speechParts(answer)[0])prepared=null
    }else answer = webResult ? webResult.answer : await response.text()
    if(session!==recording) return
    turnContext=webResult?.context?{value:webResult.context,refs:webResult.sources||[],checked:webResult.checked,at:Date.now()}:null
    if(turnContext?.value.team)footballContext=turnContext
    planButton.hidden=!webResult?.goal
    pendingItem=webResult?.pendingItem || null
    weatherDay=webResult?.weatherDay || null
    if(webResult?.topic && webResult.sources.length){
      story = {topic:webResult.topic,sources:webResult.sources,remaining:4}
    }else if(!response.headers.get("X-Niko-Context") || !story || --story.remaining<=0){
      story = null
    }
    showResults(webResult?.sources || story?.sources || [])
    if(webResult?.checked&&webResult.sources?.length){
      sources.textContent="Checked "+webResult.checked+" · View sources ("+webResult.sources.length+")"
    }
    const label = response.headers.get("X-Niko-Source")
    const link = response.headers.get("X-Niko-Link")
    citation.removeAttribute("href")
    if(link?.startsWith("https://")) citation.href = link
    citation.textContent = label ? decodeURIComponent(label) : ""
    citation.hidden = !label
    if(webResult?.scheduled) refreshSchedule()
    if(!webResult?.diagnostic && !webResult?.replay && !webResult?.scheduled && !webResult?.memory && !webResult?.clear && !webResult?.weatherDay && !webResult?.weather){
      messages.push(user,{role:"assistant",content:answer})
      if(messages.length>20) messages.splice(0,messages.length-20)
    }

    caption.dataset.schedule=webResult?.scheduled ? answer : ""
    if(!session) input.value = ""
    caption.textContent = ""
    caption.scrollTop = 0
    title.textContent = "Thinking"
    if(webResult?.ticket){
      answer=await narrateRoutine(webResult,session,turn,started)
    }else await playAnswer(answer,session,turn,false,started,prepared)
    if(turn!==playbackId) return
    if(!webResult?.clear&&!webResult?.memory&&!webResult?.replay)conversations.add(question,answer)
    if(webResult?.dashboard && !metricsPanel.open) openMetrics()
    const monitor = session?.monitor
    if(monitor && !session.paused){
      session.monitor = null
      if(monitor.noise>=4800 && monitor.quiet<4000){
        // Carry words spoken just before the end into the next turn.
        listenWithBuffer(session,monitor.chunks)
        return
      }
    }
    reset()
  }catch{
    if(session!==recording) return
    if(session) endTalk()
    reset()
    caption.textContent = answer ? answer+" (Voice unavailable.)" : "Couldn’t connect. Restart NIKO and try again."
  }
}
const clarification = "Sorry, I didn’t quite catch that. Could you repeat it?"
async function clarify(r){
  if(r!==recording || r.paused) return
  r.monitor=null
  r.track.enabled=false
  r.listening=false
  const turn=++playbackId
  source=null
  title.textContent="Thinking"
  caption.textContent=""
  citation.hidden=sources.hidden=true
  try{await playAnswer(clarification,r,turn,true)}
  catch{caption.textContent=clarification}
  finally{if(turn===playbackId) reset()}
}
function listenWithBuffer(r,chunks){
  playbackId++
  source?.stop()
  source=null
  r.monitor=null
  r.listening=true
  r.chunks=chunks
  r.length=chunks.reduce((total,chunk)=>total+chunk.length,0)
  r.voiced=1920
  r.quiet=0
  citation.hidden=sources.hidden=true
  clearCaptionStyle()
  caption.textContent="I’m listening."
  title.textContent="Listening"
}
async function checkSpeech(r,m){
  const pcm=new Float32Array(m.size)
  let offset=0
  for(const chunk of m.chunks){pcm.set(chunk,offset);offset+=chunk.length}
  const at=m.elapsed
  try{
    const response=await fetch("/speech-check",{method:"POST",headers:{"Content-Type":"application/octet-stream"},body:pcm})
    if(!response.ok) return
    const start=Number(await response.text())
    if(start<0 || !Number.isInteger(start) || r!==recording || r.monitor!==m || r.paused) return
    const buffered=[pcm.slice(Math.max(0,start-4000))]
    if(m.elapsed>at) buffered.push(...m.chunks.slice(-Math.ceil((m.elapsed-at)/128)))
    listenWithBuffer(r,buffered)
  }catch{ /* Keep playing if local detection is unavailable. */ }
  finally{m.check=null}
}
// Reject soft input here. The local speech detector validates sustained speech.

function monitorSpeech(r,data){
  const m=r.monitor
  let power=0
  for(const x of data) power+=x*x
  const loud=Math.sqrt(power/data.length)>=micLevel.floor
  m.chunks.push(data)
  m.size+=data.length
  m.elapsed+=data.length
  while(m.size>32000) m.size-=m.chunks.shift().length
  if(loud){m.noise+=data.length;m.quiet=0}
  else m.quiet+=data.length
  if(m.quiet>4000) m.noise=0
  if(m.noise>=4800 && m.size>16000 && !m.check && m.elapsed-(m.last||0)>=1600){
    m.last=m.elapsed
    m.check=checkSpeech(r,m)
  }
}
function clearCaptionStyle(){
  caption.classList.remove("finished","revealing")
  delete caption.dataset.rest
}
function revealWords(node,start,marks,words,full,offset,turn){
  const times = marks.length===words.length ? marks : words.map((_,i)=>i*node.buffer.duration*1000/words.length)
  let shown=0
  function tick(){
    if(turn!==playbackId || source!==node) return
    const now=(audio.currentTime-start)*1000
    const previous=shown
    while(shown<words.length && now>=times[shown]) shown++
    if(shown!==previous){
      const stop=words[shown-1].index+words[shown-1][0].length+offset
      caption.textContent=full.slice(0,stop)
      caption.dataset.rest=full.slice(stop)
      const range=document.createRange()
      range.selectNodeContents(caption)
      const last=Array.from(range.getClientRects()).at(-1)
      if(last) caption.scrollTop+=Math.max(0,last.bottom-caption.getBoundingClientRect().bottom+2)
    }
    if(shown<words.length) requestAnimationFrame(tick)
  }
  tick()
}
async function playAnswer(answer,session,turn,clarifying=false,started=null,prepared=null){
    clearCaptionStyle()
    const parts = speechParts(answer)
    const full=parts.join(" ")
    let offset=0
    let next = prepared || synthesise(parts[0])
    for(let i=0;i<parts.length;i++){
      const {clip,error,marks} = await next
      if(turn!==playbackId || session!==recording) return
      if(error) throw error
      const node = audio.createBufferSource()
      node.buffer = clip
      const analyser = audio.createAnalyser()
      meter = analyser
      meter.fftSize = 1024
      samples = new Float32Array(meter.fftSize)
      node.connect(meter).connect(audio.destination)
      const ended = new Promise(resolve=>{node.onended=resolve})
      source = node
      if(session && !session.paused && !session.monitor && !clarifying){
        session.track.enabled = true
        session.monitor = {chunks:[],size:0,elapsed:0,noise:0,quiet:0,check:null}
      }
      const start=audio.currentTime
      node.start(start)
      if(!i && started!==null) recordTime(performance.now()-started)
      caption.classList.add("revealing")
      caption.dataset.rest=full.slice(caption.textContent.length)
      revealWords(node,start,marks,[...parts[i].matchAll(/\S+/g)],full,offset,turn)
      offset+=parts[i].length+1
      title.textContent = "Speaking"
      button.textContent = "Stop"
      input.required = button.disabled = false
      if(i+1<parts.length) next = synthesise(parts[i+1])
      await ended
      analyser.disconnect()
      if(turn!==playbackId) return
      caption.textContent=full.slice(0,offset-1)
      caption.dataset.rest=full.slice(offset-1)
    }
    clearCaptionStyle()
    caption.textContent=answer
    caption.classList.add("finished")
}
let backdrop
function resize(){
  const scale = Math.min(devicePixelRatio,2)
  canvas.width = canvas.clientWidth*scale
  canvas.height = canvas.clientHeight*scale
  radius = Math.min(canvas.width*.29,canvas.height*.213)
  ctx.setTransform(radius,0,0,radius,canvas.width*.5,canvas.height*.42)
  backdrop = ctx.createRadialGradient(0,0,0,0,0,Math.max(canvas.width,canvas.height)*.66/radius)
  backdrop.addColorStop(0,"#0a3159")
  backdrop.addColorStop(.46,"#081e40")
  backdrop.addColorStop(1,"#030b20")
}
resize()
window.onresize = resize
const tau = Math.PI*2, {sin,cos,random} = Math
const dust = Array.from({length:3800},()=>[random()*tau,random()**3,random(),random()])
const gentle = matchMedia("(prefers-reduced-motion: reduce)").matches
let spin = -Math.PI/2
let previousFrame = 0
function frame(ms){
  const dt = Math.min(100, ms - previousFrame)
  previousFrame = ms
  const t = gentle ? 0 : ms*.001
  let power = 0
  if(source){
    meter.getFloatTimeDomainData(samples)
    for(const x of samples) power += x*x

    const rms = Math.sqrt(power/samples.length)
    power = Math.min(1,Math.sqrt(Math.max(0,rms-.005)*8))
  }
  // Rise on syllables, then ease down through short gaps.
  const responseMs = power > energy ? 65 : 145
  energy += (power-energy)*(1-Math.exp(-dt/responseMs))
  const pulse = recording?.listening ? .1 : title.textContent==="Thinking" ? .05 : 0
  const light = energy * (gentle ? .08 : .20) + pulse*(gentle ? .5 : .65+.35*sin(t*3))
  const e = gentle ? 0 : energy*.18
  const r = 1+.016*sin(t*1.6)+e*.034
  ctx.globalCompositeOperation = "source-over"
  ctx.fillStyle = backdrop
  ctx.fillRect(-canvas.width/radius,-canvas.height/radius,2*canvas.width/radius,2*canvas.height/radius)
  ctx.globalCompositeOperation = "lighter"

  const palette=palettes[preferences.glow]
  const glow = ctx.createRadialGradient(0,0,0,0,0,r*1.8)
  for(const [pos,color] of [[0,"#00132c22"],[.38,"#00399833"],[.51,palette[0]+"68"],[.555,palette[1]+"a0"],[.61,palette[2]+"52"],[1,"#000bff00"]]) glow.addColorStop(pos,color)
  ctx.globalAlpha = .35 + light*.65
  ctx.fillStyle = glow
  ctx.fillRect(-2,-2,4,4)
  const halo = ctx.createRadialGradient(0,0,r*.54,0,0,r*1.56)
  halo.addColorStop(0,"#004cff00")
  halo.addColorStop(.45,palette[3]+"ad")
  halo.addColorStop(1,"#005cff00")
  ctx.globalAlpha = light
  ctx.fillStyle = halo
  ctx.fillRect(-2,-2,4,4)
  ctx.globalAlpha = .44 + light*.56
  function wave(a,b){
    return r+(.053+e*.018)*sin(3*a+t+b)+.032*cos(7*a-t*1.3+b*2)+.014*sin(13*a+t*2-b)+e*.006*sin(39*a+t*11+b)
  }
  for(let j=0;j<46;j++){
    ctx.beginPath()
    for(let i=0;i<=480;i++){
      const a=i*tau/480, d=wave(a,j*.077+sin(t+j*.1)*.45)
      ctx.lineTo(d*cos(a),d*sin(a))
    }
    ctx.strokeStyle = j%4 ? palette[4]+"39" : palette[5]+"a0"
    ctx.lineWidth = .0026+light*.002
    ctx.stroke()
  }
  // Follow the existing strands with a tapered clockwise highlight.
  if (!gentle && energy > .005) {
    spin += dt*.001*(1.35 + .65*energy)
    const arc = ctx.createConicGradient(spin-Math.PI,0,0)
    arc.addColorStop(0,'#008aff00')
    arc.addColorStop(.30,'#008aff00')
    arc.addColorStop(.46,palette[6]+"68")
    arc.addColorStop(.5,palette[7]+"ed")
    arc.addColorStop(.55,'#00afff00')
    arc.addColorStop(1,'#00afff00')
    ctx.strokeStyle = arc
    ctx.globalAlpha = .32*Math.sqrt(energy)
    ctx.lineWidth = .012
    for(let j=0;j<46;j+=4){
      ctx.beginPath()
      for(let i=-100;i<=30;i++){
        const a=spin+i*tau/480, d=wave(a,j*.077+sin(t+j*.1)*.45)
        ctx.lineTo(d*cos(a),d*sin(a))
      }
      ctx.stroke()
    }
  }
  for(const [angle,spread,speed,size] of dust){
    const a = angle+t*(.05+speed*.14)
    const spark = speed>.84
    const d = wave(a,speed*4)+spread*(spark ? .5+e*.15 : (speed-.33)*1.15)
    const w = .0015+size**4*.009
    ctx.fillStyle = speed>.55 ? palette[8] : palette[9]
    ctx.globalAlpha = (.4+.6*light)*(.25+.75*size)*(1-spread*.8)
    ctx.fillRect(d*cos(a),d*sin(a),w,w)
    if(spark && size>.69){
      ctx.globalAlpha *= light*.32
      ctx.beginPath()
      ctx.arc(d*cos(a),d*sin(a),w*2.5,0,tau)
      ctx.fill()
    }
  }
  ctx.globalAlpha = 1
  requestAnimationFrame(frame)
}
requestAnimationFrame(frame)







const talk = document.querySelector("#talk"), mute = document.querySelector("#mute")
const textMode = document.querySelector("#textMode"), end = document.querySelector("#end")
const hint = document.querySelector("#hint")
const enableButton = document.querySelector("#enableWake")
function updateHint(){
  const ready = recording?.waiting && recording.listening && recording.track?.enabled
  hint.hidden = muted || input.disabled || (!ready && (wakeEnabled || !!recording))
  enableButton.hidden = !!ready
  document.querySelector("#suggestion").hidden = !ready
}
let wakeEnabled = localStorage.getItem("wakeEnabled")!=="false"
let recording = null, muted = localStorage.getItem("micMuted")==="true"
function updateMute(){
  const active = !!recording && !recording.waiting
  actionsButton.disabled = !active && input.disabled
  talk.disabled = muted || (!recording && input.disabled)
  mute.textContent = muted ? "Unmute mic" : "Mute mic"
  mute.setAttribute("aria-pressed",String(muted))
  talk.setAttribute("aria-pressed",String(active))
  updateHint()
  textMode.setAttribute("aria-pressed",String(!active))
  form.hidden = active
  end.hidden = !active
}
function endTalk(notice=muted ? "Unmute the microphone to talk." : wakeEnabled ? "" : "Select Talk freely to speak instead of typing."){
  const r = recording
  if(!r) return
  if(!r.waiting) weatherDay=null
  recording = null
  r.stream?.getTracks().forEach(t=>t.stop())
  r.context?.close()
  if(source) source.stop()
  reset()
  sources.hidden = true
  citation.hidden = true
  clearCaptionStyle()
  caption.textContent = notice
}
function resumeListening(r){
  if(recording!==r || r.paused) return
  if(r.queued){
    const command = r.queued
    r.queued = ""
    ask(command,r)
    return
  }
  r.monitor=null
  r.chunks = []
  r.length = r.voiced = r.quiet = 0
  r.listening = true
  r.track.enabled = true
  updateHint()
  title.textContent = r.waiting ? "Ready" : "Listening"
}
async function finishTurn(r){
  const started=performance.now()-r.quiet/16
  r.transcribing = true
  r.listening = false
  r.track.enabled = false
  updateHint()
  if(!r.waiting) title.textContent = "Transcribing"
  const pcm = new Float32Array(r.length)
  let offset = 0
  for(const chunk of r.chunks){pcm.set(chunk,offset);offset+=chunk.length}
  r.chunks = []
  try{
    const response = await fetch(r.waiting?"/wake":"/listen",{method:"POST",headers:{"Content-Type":"application/octet-stream"},body:pcm})
    if(!response.ok) throw Error()
    const text = (await response.text()).trim()
    if(recording!==r) return
    r.transcribing = false
    if(r.paused || r.queued){resumeListening(r);return}
    if(text==="command:end"){
      if(r.waiting) resumeListening(r)
      else end.click()
      return
    }
    if(r.waiting){
      if(!text.startsWith("wake:")){resumeListening(r);return}
      r.waiting = false
      updateMute()
      const question = text.slice(5).trim()
      if(question){await ask(question.slice(0,1000),r,started);return}
      caption.textContent = "Listening. Pause to send your message."
      resumeListening(r)
      return
    }

    if(/^end conversation[.!?]*$/i.test(text)){end.click();return}
    if(/^go to sleep[.!?]*$/i.test(text)){endTalk();return}
    if(!text){resumeListening(r);return}
    if(text==="command:unclear"){await clarify(r);return}
    await ask(text.slice(0,1000),r,started)
  }catch{
    if(recording===r){wakeEnabled=false;endTalk("Couldn’t transcribe. Choose Talk freely to retry.")}
  }
}
function hear(r,data){
  if(recording!==r || r.paused) return
  if(r.monitor){monitorSpeech(r,data);return}
  if(!r.listening) return
  let sum = 0
  for(const x of data) sum += x*x
  const loud = Math.sqrt(sum/data.length)>=micLevel.floor
  r.chunks.push(data)
  r.length += data.length
  if(loud){r.voiced+=data.length;r.quiet=0}
  else r.quiet+=data.length
  // Retain 400 ms before speech. End a turn after 0.8 seconds of quiet.
  if(r.voiced<1920){
    if(r.quiet>3200) r.voiced=0
    while(r.length>6400) r.length-=r.chunks.shift().length
  }else if(r.quiet>=(r.waiting?8800:10400) || r.length>=480000) finishTurn(r)
}
async function startTalk(waiting){
  if(muted || recording || input.disabled) return
  const prior = caption.textContent
  const keepReply = waiting && (caption.dataset.schedule===prior || !sources.hidden || messages.at(-1)?.content===prior)
  const r = recording = {waiting}
  updateMute()
  if(!keepReply){clearCaptionStyle();caption.textContent = "Allow microphone access to start."}
  try{
    audio ||= new AudioContext()
    r.context = new AudioContext({sampleRate:16000})
    await r.context.audioWorklet.addModule("/mic-buffer.js")
    if(recording!==r) return
    r.stream = await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}})
    if(recording!==r){r.stream.getTracks().forEach(t=>t.stop());return}
    r.track = r.stream.getAudioTracks()[0]
    await Promise.all([audio.resume(),r.context.resume()])
    if(recording!==r)return
    r.track.onended = ()=>{if(recording===r){wakeEnabled=false;endTalk("Microphone disconnected.")}}
    r.buffer = new AudioWorkletNode(r.context,"mic-buffer",{numberOfOutputs:0})
    r.buffer.port.onmessage = ({data})=>hear(r,data)
    r.context.createMediaStreamSource(r.stream).connect(r.buffer)
    caption.textContent = keepReply ? prior : waiting ? "" : "Speak naturally. Pause to send each message."
    resumeListening(r)
  }catch(error){
    if(recording===r){wakeEnabled=false;endTalk(error.name==="NotAllowedError" ? "Allow microphone access to talk." : "Microphone unavailable. Check your audio settings.")}
  }
}
function autoWake(){
  if(!conversations.panel.open && !planPanel.open && !document.querySelector("#alertPanel").open && !document.querySelector("#visionPanel").open && !document.querySelector("#routinePanel").open && !metricsPanel.open && !settingsPanel.open && !document.querySelector("#schedulePanel").open && !memoryPanel.open && !commands.open && wakeEnabled && !document.hidden && !muted && !recording && !input.disabled) startTalk(true)
}
function enableWake(value){
  wakeEnabled=value
  localStorage.setItem("wakeEnabled",String(value))
}
textMode.onclick = ()=>{enableWake(false);endTalk("Text mode. Microphone off.")}
enableButton.onclick = ()=>{enableWake(true);endTalk();autoWake()}
talk.onclick = ()=>{endTalk();startTalk(false)}
end.onclick = ()=>{forgetConversation();endTalk()}
mute.onclick = ()=>{
  muted = !muted
  localStorage.setItem("micMuted",String(muted))
  if(muted){reportPresence(true,true);endTalk("Microphone muted.")}
  updateMute()
  autoWake()
}
window.addEventListener("keydown",event=>{if(event.key==="Escape" && !document.querySelector("dialog[open]"))textMode.click()})
const tabId=crypto.randomUUID()
function reportPresence(visible,mute=false){
  const body=JSON.stringify({tab:tabId,visible,mute,rate:preferences.rate,tone:preferences.tone,length:preferences.length})
  fetch("/presence",{method:"POST",headers:{"Content-Type":"application/json"},body,keepalive:true}).catch(()=>{})
}
reportPresence(!document.hidden)
setInterval(()=>{if(!document.hidden) reportPresence(true)},2000)
document.addEventListener("visibilitychange",()=>{
  reportPresence(!document.hidden)
  if(document.hidden){endTalk()}else autoWake()
})
window.addEventListener("pagehide",()=>{reportPresence(false);endTalk()})
updateMute()
autoWake()











// The desktop host changes the existing window without reloading the voice session.
;(()=>{
  const host=window.chrome?.webview
  if(!host)return
  const byId=id=>document.getElementById(id), root=document.body
  const float=byId("floatButton"), smallTalk=byId("globeTalk"), smallMute=byId("globeMute")
  let suspended=false, origin=null, lastState=""
  const mini=()=>root.classList.contains("mini")
  function sync(){
    if(!mini())return
    const active=recording&&!recording.waiting
    root.classList.toggle("miniHint",!active&&!source&&!input.disabled&&(caption.textContent===""||caption.textContent.startsWith("Type a message")||caption.textContent.startsWith("Select Talk freely")))
    root.dataset.globeHint=recording?.waiting?"Say Hey Niko to begin":"Drag to move. Double-click to expand."
    smallTalk.textContent=active?"End":source?"Stop":"Talk"
    smallTalk.disabled=!active&&!source&&talk.disabled
    smallMute.textContent=muted?"Unmute":"Mute"
    byId("globeVision").disabled=!!source||input.disabled
    const state=!source&&!active&&!input.disabled&&byId("dueAlert").hidden&&byId("headsUp").hidden?"quiet":"active"
    if(lastState!==state){host.postMessage(state);lastState=state}
  }
  function setView(value,notify=true){
    if(notify)host.postMessage(value?"float":"expand")
    root.classList.toggle("mini",value)
    lastState=""
    origin=null
    sync()
    requestAnimationFrame(resize)
  }
  float.hidden=false
  float.onclick=()=>setView(true)
  window.restoreNiko=()=>{suspended=false;setView(false,false)}
  byId("expandGlobe").onclick=()=>setView(false)
  smallMute.onclick=()=>{mute.click();sync()}
  smallTalk.onclick=()=>{
    if(recording&&!recording.waiting)end.click()
    else if(source){source.stop();reset()}
    else talk.click()
    sync()
  }
  byId("globeVision").onclick=()=>openScreen()
  root.addEventListener("dblclick",e=>{
    if(mini()&&!e.target.closest("button"))setView(false)
  })
  root.addEventListener("pointerdown",e=>{
    if(mini()&&e.button===0&&!e.target.closest("button"))origin=[e.screenX,e.screenY]
  })
  root.addEventListener("pointermove",e=>{
    if(!origin||!mini()||!(e.buttons&1))return
    if(Math.hypot(e.screenX-origin[0],e.screenY-origin[1])>=4){
      origin=null
      host.postMessage("drag")
    }
  })
  root.addEventListener("pointerup",()=>origin=null)
  new MutationObserver(()=>{
    const open=!!document.querySelector("dialog[open]")
    if(open&&mini()){suspended=true;setView(false)}
    else if(!open&&suspended){suspended=false;setView(true)}
  }).observe(root,{attributes:true,attributeFilter:["open"],subtree:true})
  setInterval(sync,240)
})()

;(()=>{
  const get=id=>document.getElementById(id)
  const panel=get("alertPanel"), banner=get("headsUp"), list=get("alertList")
  const options={learning:"Learn and suggest routine times",breaks:"Suggest a break after study timers",reminder:"Reminders within 5 minutes",timer:"Last minute of longer timers",battery:"Battery at 20% or less, unplugged",cpu:"CPU at 90% for a minute",memory:"Memory at 90% for a minute",tray:"Quiet Windows notifications"}
  const switches={}
  let paused=false, last="", next=null, queue=Promise.resolve()
  function node(parent,tag,text){
    const el=document.createElement(tag)
    el.textContent=text
    parent.append(el)
    return el
  }
  for(const [key,name] of Object.entries(options)){
    const box=node(node(get(["learning","breaks"].includes(key)?"personalOptions":"alertOptions"),"label",name),"input","")
    switches[key]=box
    box.type="checkbox"
    box.onchange=()=>update({op:"set",key,enabled:box.checked})
  }
  const editRoutines=()=>{
    next=()=>get("routinesButton").click()
    panel.close()
  }
  get("personalEdit").onclick=editRoutines
  let previousProfile=""
  function renderProfile(state){
    const signature=JSON.stringify([state.patterns,state.prefs.learning,state.paused])
    if(signature===previousProfile)return
    previousProfile=signature
    const cards=get("patterns")
    cards.replaceChildren()
    for(const item of state.patterns){
      const card=node(cards,"article","")
      const row=node(card,"div","")
      row.className="alertRow"
      const name=item.mode==="study"?"Study":"Workout"
      node(row,"strong",name)
      node(row,"span",item.usual||(!state.prefs.learning?"Off":item.days?"Learning":"No history")).className="usual"
      const info=node(card,"div","")
      info.className="alertRow"
      let evidence=item.usual?item.matches+" days near this time":item.matches+" of 3 similar days"
      if(!item.available)evidence="Set up this routine to get suggestions."
      else if(item.done)evidence+=". Started today."
      node(info,"span",evidence)
      if(item.days){
        const clear=node(info,"button","Forget times")
        clear.setAttribute("aria-label","Forget "+name+" times")
        clear.onclick=()=>{
          if(clear.textContent==="Confirm"){
            clear.disabled=true
            update({op:"forget",key:item.mode})
            return
          }
          clear.textContent="Confirm"
          setTimeout(()=>clear.textContent="Forget times",4000)
        }
      }
    }
    get("personalStatus").textContent=(state.prefs.learning?"":"Learning is off. ")+(state.paused?"Alerts are paused. ":"")+"Only the first start time per routine each day is kept on this PC for 28 days. Forgetting times keeps your routines and playlist."
  }
  function update(data={}){
    queue=queue.then(async()=>{
      const response=await post("/alerts",data)
      if(!response.ok)throw Error()
      const state=await response.json()
      if(last===JSON.stringify(state)&&!data.op)return
      last=JSON.stringify(state)
      const {alerts,prefs}=state
      renderProfile(state)
      paused=state.paused
      for(const key in switches)switches[key].checked=!!prefs[key]
      get("pauseAlerts").textContent=paused?"Resume alerts":"Pause for 1 hour"
      get("alertStatus").textContent=paused?"Paused until "+new Date(1000*prefs.until).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})+". Timers and alarms still ring.":"Pausing alerts keeps your timers, reminders and alarms running."
      banner.hidden=paused||!alerts.length
      banner.textContent=alerts.length>1?alerts.length+" active alerts":alerts[0]?.text||""
      get("clearAlerts").hidden=!alerts.length
      list.textContent=alerts.length?"":"No active alerts"
      for(const item of alerts){
        const card=node(list,"article",item.text)
        const row=node(card,"div","")
        row.className="alertRow"
        const scheduled=["timer","reminder"].includes(item.category)
        if(item.category==="learning")node(row,"button","View routines").onclick=editRoutines
        else if(item.category!=="battery"&&item.category!=="breaks")node(row,"button",scheduled?"View schedule":"System monitor").onclick=()=>{
          next=scheduled?openSchedule:openMetrics
          panel.close()
        }
        node(row,"button","Dismiss").onclick=()=>update({op:"dismiss",key:item.key})
      }
    }).catch(()=>{
      last=previousProfile=""
      get("personalStatus").textContent="Could not reach NIKO. Changes may not have been saved."
      banner.hidden=true
      get("alertStatus").textContent="Could not reach NIKO. Check your connection."
    })
  }
  get("personalButton").onclick=()=>openPanel(true)
  get("alertsButton").onclick=banner.onclick=()=>openPanel(false)
  function openPanel(personal){
    get("alertTitle").textContent=personal?"Personalization":"Proactive alerts"
    get("personalView").hidden=!personal
    get("alertsView").hidden=personal
    if(recording){
      recording.paused=true
      recording.listening=false
      if(recording.track)recording.track.enabled=false
    }
    panel.showModal()
    update()
  }
  get("alertClose").onclick=()=>panel.close()
  panel.onclose=()=>{
    if(next){const open=next;next=null;open();return}
    if(recording?.paused){
      recording.paused=false
      if(!input.disabled&&!recording.transcribing)resumeListening(recording)
    }else autoWake()
  }
  get("pauseAlerts").onclick=()=>update({op:paused?"resume":"pause"})
  get("clearAlerts").onclick=()=>update({op:"clear"})
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)update()})
  setInterval(()=>{if(!document.hidden)update()},5000)
  update()
})()
