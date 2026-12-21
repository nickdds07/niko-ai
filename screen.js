function screenRequest(text){
  const q=text.toLowerCase().replace(/[’']/g,"").replace(/[.?!,]/g,"").trim()
  return /^(?:(?:can|could|would) you )?(?:please )?(?:(?:whats|what is|what do you see|what rocket is|what is this|what can you see) on (?:my|the) screen|(?:read|look at|identify|describe|summarize|analyse|analyze|explain|check|scan|help me understand) (?:whats on )?(?:my|the|this) (?:screen|error|code|chart|window|image|picture|photo|rocket)(?: on (?:my|the) screen)?|(?:open|start) screen awareness)$/.test(q)
}
const openScreen=(()=>{
  const el=id=>document.getElementById("vision"+id)
  const panel=el("Panel"), img=el("Image").querySelector("img"), hint=el("Image").querySelector("span")
  const status=el("Status"), question=el("Question"), native=window.chrome?.webview
  const prompts=["Explain the visible error and suggest one specific fix.","Summarize the important visible information in three short sentences.","Explain what the visible code does and any clear mistakes.","Describe what is visible in this selection."]
  prompts.push("What is in this photo? Point out the clues and say what you can identify.")
  function research(answer){
    const match=answer.match(/search terms?\s*:\s*([^\n]+)/i)
    let candidate=(match?.[1]||"").replace(/[^\w .'-]/g," ").trim().replace(/\s+/g," ").replace(/\.$/,"")
    if(/\bnasa\b/i.test(candidate)&&/rocket|launch/i.test(candidate)&&candidate.split(" ").length>5)candidate="NASA rocket"
    el("Query").value=/\d{7,}|[a-z0-9]{28,}/i.test(candidate)?"":candidate.slice(0,90)
    el("Research").hidden=false
    return answer.split(/search terms?\s*:/i)[0].trim()||answer
  }
  el("Search").onclick=async()=>{
    const query=el("Query").value.trim(), target=el("Links")
    if(!query){target.textContent="Enter a public subject first.";return}
    const id=version
    el("Search").disabled=true
    target.textContent="Looking for related sources..."
    try{
      const res=await post("/vision-search",{query,image:img.src.split(",")[1]})
      const data=await res.json()
      if(version!==id)return
      if(data.error){target.textContent=data.error;return}
      target.textContent=data.matches.length?"Close visual match. Check the archive caption before relying on it.":"No verified photo match. Related articles alone cannot identify this image."
      for(const [title,items] of [["NASA photo match",data.matches],["Recent reporting",data.news],["Background",data.context]]){
        if(!items.length)continue
        const h=document.createElement("h3")
        h.textContent=title
        target.append(h)
        for(const item of items){
          const a=document.createElement("a")
          a.href=item.url;a.target="_blank";a.rel="noreferrer noopener"
          a.textContent=item.name+" / "+item.excerpt
          target.append(a)
          if(item.detail)target.append(document.createTextNode(item.detail))
        }
      }
      if(!data.news.length&&!data.context.length&&!data.matches.length)target.textContent="No reliable results returned. Try fewer keywords or check your connection."
      target.scrollIntoView({block:"nearest"})
    }catch{if(id===version)target.textContent="Search unavailable. Try again shortly."}
    finally{if(id===version)el("Search").disabled=false}
  }
  function clearSearch(){
    el("Research").hidden=true
    el("Links").replaceChildren()
    el("Search").disabled=false
    el("Query").value=""
  }
  let version=0, pending, player, clip, selecting=false, busy=false, speechRun=0, finish
  function silence(){
    speechRun++
    finish?.()
    finish=null
    if(player){player.pause();player.removeAttribute("src");player=null}
    if(clip){URL.revokeObjectURL(clip);clip=null}
    el("Speak").textContent="Read aloud"
  }
  let lastQuestion=""
  el("Simplify").onclick=()=>{
    question.value=("Explain the same visible subject in simple terms in two short sentences. Original question: "+lastQuestion).slice(0,500)
    el("Ask").click()
  }
  function refresh(){
    el("Ask").disabled=busy||img.hidden||!question.value.trim()
    el("Clear").hidden=img.hidden
    el("Select").hidden=!native
    el("Ask").textContent=busy?"Analyzing...":"Analyze"
    for(const node of panel.querySelectorAll("#visionModes button,#visionFile,#visionSelect,textarea"))node.disabled=busy
  }
  function clear(){
    clearSearch()
    version++
    pending?.abort()
    pending=null
    silence()
    busy=selecting=false
    el("Upload").value=""
    lastQuestion=""
    img.removeAttribute("src")
    img.hidden=true
    hint.hidden=false
    status.textContent=""
    el("Simplify").hidden=el("StudyHint").hidden=true
    el("Speak").hidden=true
    refresh()
  }
  async function load(source){
    clear()
    const id=version
    try{
      const pic=new Image()
      pic.src=source
      await pic.decode()
      if(id!==version||!panel.open)return
      if(pic.width*pic.height>16000000 || Math.min(pic.width,pic.height)<12)throw Error()
      const scale=Math.min(1,1440/pic.width,1080/pic.height)
      const c=document.createElement("canvas")
      c.width=Math.round(pic.width*scale);c.height=Math.round(pic.height*scale)
      const ctx=c.getContext("2d")
      ctx.fillStyle="white";ctx.fillRect(0,0,c.width,c.height)
      ctx.drawImage(pic,0,0,c.width,c.height)
      img.src=c.toDataURL("image/jpeg",.95)
      img.hidden=false;hint.hidden=true
      refresh()
    }catch{if(id===version)status.textContent="Choose a clear PNG, JPEG or WebP image under 16 megapixels."}
  }
  el("Select").onclick=()=>{
    clear()
    selecting=true
    status.textContent="Drag over the area you want to share. Press Esc to cancel."
    native.postMessage("select-region")
  }
  native?.addEventListener("message",e=>{
    if(!panel.open||!selecting)return
    selecting=false
    if(typeof e.data==="string"&&e.data.startsWith("data:image/png;base64,"))load(e.data)
    else status.textContent=e.data==="cancel"?"Selection cancelled.":"Could not capture that area. Try a smaller selection."
  })
  el("File").onclick=()=>el("Upload").click()
  el("Upload").onchange=async e=>{
    const file=e.target.files[0]
    if(!file)return
    clear()
    if(!["image/png","image/jpeg","image/webp"].includes(file.type)||file.size>24000000){
      status.textContent="Choose a PNG, JPEG or WebP file under 24 MB."
      return
    }
    const url=URL.createObjectURL(file)
    try{await load(url)}finally{URL.revokeObjectURL(url)}
  }
  el("Clear").onclick=clear
  el("Close").onclick=()=>panel.close()
  question.oninput=refresh
  el("Modes").querySelectorAll("button").forEach((b,i)=>b.onclick=()=>{question.value=prompts[i];refresh()})
  el("Ask").onclick=async()=>{
    if(busy||img.hidden||!question.value.trim())return
    silence()
    const id=++version
    clearSearch()
    busy=true
    pending=new AbortController()
    el("Simplify").hidden=el("StudyHint").hidden=true
    el("Speak").hidden=true
    status.textContent="Analyzing on this PC. Reading the selection."
    refresh()
    try{
      const response=await fetch("/vision",{method:"POST",headers:{"Content-Type":"application/json"},
        signal:pending.signal,body:JSON.stringify({stream:true,identify:question.value===prompts[4],image:img.src.split(",")[1],question:question.value})})
      if(!response.ok)throw Error()
      const reader=response.body.pipeThrough(new TextDecoderStream()).getReader()
      let buffer="",data
      while(true){
        const part=await reader.read()
        if(id!==version)return
        if(part.done)break
        buffer+=part.value
        const lines=buffer.split("\n")
        buffer=lines.pop()
        for(const line of lines){
          data=JSON.parse(line)
          if(data.partial)status.textContent=data.partial
        }
      }
      if(!data?.answer&&!data?.error)throw Error()
      status.textContent=data.answer?research(data.answer):data.error
      if(data.archive){
        const link=document.createElement("a")
        link.href=data.archive.url
        link.target="_blank";link.rel="noopener noreferrer"
        link.textContent="View the NASA archive photo"
        el("Links").append(link)
        el("Query").value=data.archive.title.slice(0,90)
      }
      if(data.answer){
        if(!question.value.startsWith("Explain the same visible subject"))lastQuestion=question.value
        el("Simplify").hidden=false
        el("StudyHint").hidden=!/\b(?:homework|assignment|worksheet|study guide|coursework)\b/i.test(data.answer)
      }
      el("Speak").hidden=!data.answer
    }catch{if(id===version)status.textContent="Couldn't reach NIKO's local vision service."}
    finally{if(id===version){busy=false;refresh()}}
  }
  el("Speak").onclick=async()=>{
    if(player){silence();return}
    const run=++speechRun
    const b=el("Speak")
    const lines=speechParts(status.textContent)
    async function fetchAudio(text){
      try{return await (await post("/voice",{text,tone:preferences.tone,rate:preferences.rate})).blob()}
      catch{return null}
    }
    b.disabled=true;b.textContent="Preparing..."
    try{
      let next=fetchAudio(lines[0])
      for(let i=0;i<lines.length;i++){
        const blob=await next
        if(run!==speechRun||!blob)return
        clip=URL.createObjectURL(blob)
        player=new Audio(clip)
        const done=new Promise(resolve=>{finish=player.onended=player.onerror=resolve})
        await player.play()
        if(run!==speechRun)return
        b.disabled=false;b.textContent="Stop reading"
        if(i+1<lines.length)next=fetchAudio(lines[i+1])
        await done
        if(run!==speechRun)return
        URL.revokeObjectURL(clip)
        clip=null
      }
    }catch{}finally{if(run===speechRun)silence();b.disabled=false}
  }
  panel.onclose=()=>{
    clear()
    question.value=""
    if(recording?.paused){
      recording.paused=false
      if(!input.disabled&&!recording.transcribing)resumeListening(recording)
    }else autoWake()
  }
  function open(q=""){
    if(panel.open)return
    if(recording){
      recording.paused=true
      recording.listening=false
      if(recording.track)recording.track.enabled=false
    }
    title.textContent="Idle"
    button.disabled=input.disabled=false
    clear()
    question.value=prompts[/error/i.test(q)?0:/summar/i.test(q)?1:/code/i.test(q)?2:4]
    panel.showModal()
    post("/vision-ready",{}).catch(()=>{})
    refresh()
  }
  el("Button").onclick=()=>open()
  return open
})()
