const memoryKey = "niko.saved.v1"
const memoryPanel = document.querySelector("#memoryPanel")
const memoryList = document.querySelector("#memoryList")
const memoryStatus = document.querySelector("#memoryStatus")
const cleanNote = text=>text.replace(/[\p{Extended_Pictographic}\p{Regional_Indicator}\p{Emoji_Modifier}\u20e3\ufe0f\u200d]/gu," ").replace(/\s+/g," ").trim().replace(/[.!?]+$/,"")
function readMemories(){
  const rows=JSON.parse(localStorage.getItem(memoryKey)||"[]")
  if(!Array.isArray(rows) || rows.some(row=>typeof row!=="string")) throw Error("Invalid memories")
  return rows.map(cleanNote).filter(Boolean)
}
function savedCommand(question){
  const reply=answer=>({answer,memory:true})
  const q=cleanNote(question).replace(/^(?:hey[ ,]+)?niko[ ,]+/i,"")
  const match=q.match(/^(?:(?:can|could|would) you )?(?:please )?(?:remember(?! (?:when|what|how|where|why|if|who|whether)\b)|save (?:a |this )?memory|keep in mind)(?: that)?[ ,:]+(.+)$/i)
  const rows=readMemories()
  if(match){
    const note=match[1].trim()
    if(/^(?:this|that|it|me|to\b.*)$/i.test(note)) return reply("Tell me the specific detail to save. I can't schedule reminders here.")
    if(/\b(?:password|passphrase|secret|passcode|pin|credit card|api key|token|social security)\b|(?:\d[ -]?){13,}/i.test(note)) return reply("Please keep sensitive information out of saved memories.")
    if(note.length>160) return reply("Please shorten that memory to 160 characters or less.")
    if(rows.some(row=>row.toLowerCase()===note.toLowerCase())) return reply("That's already saved.")
    if(rows.length>=12) return reply("All twelve memory slots are full. Delete one in Memory first.")
    try{localStorage.setItem(memoryKey,JSON.stringify([note,...rows]))}
    catch{return reply("I couldn't save that in this browser.")}
    return reply("I'll remember that. You can review it in Memory.")
  }
  if(/^(?:what (?:do you (?:remember|know) about me|do you remember|have you saved)|(?:show|list|review)(?: me)?(?: my| your)?(?: saved)? memories)$/i.test(q)){
    if(!rows.length) return reply("You don't have any saved memories yet.")
    openMemories()
    return reply("I've opened your saved memories.")
  }
  if(/^(?:forget|remove|delete) (?:my |the |that |all |a )?(?:saved )?memor(?:y|ies)$/i.test(q)){
    openMemories()
    return reply("Choose the memory you want to delete.")
  }
  return null
}
function renderMemories(){
  memoryList.replaceChildren()
  const rows=readMemories()
  memoryStatus.textContent=rows.length+" of 12 saved"
  if(!rows.length) memoryList.textContent="No saved memories yet."
  for(const note of rows){
    const row=document.createElement("div"),remove=document.createElement("button")
    row.append(note,remove)
    remove.textContent="Delete"
    remove.disabled=input.disabled
    remove.onclick=()=>{
      if(input.disabled) return
      try{
        const keep=readMemories().filter(item=>item!==note)
        if(keep.length) localStorage.setItem(memoryKey,JSON.stringify(keep))
        else localStorage.removeItem(memoryKey)
      }catch{memoryStatus.textContent="Couldn't delete this memory.";return}
      forgetConversation()
      clearCaptionStyle()
      caption.textContent="Memory deleted. Conversation cleared."
      renderMemories()
      document.querySelector("#memoryDone").focus()
    }
    memoryList.append(row)
  }
}
function openMemories(){
  if(recording){
    recording.paused=true
    recording.listening=false
    if(recording.track) recording.track.enabled=false
  }
  renderMemories()
  memoryPanel.showModal()
}
document.querySelector("#memoryButton").onclick=openMemories
document.querySelector("#memoryDone").onclick=()=>memoryPanel.close()
memoryPanel.onclose=()=>{
  if(recording?.paused){
    recording.paused=false
    if(!input.disabled && !recording.transcribing) resumeListening(recording)
  }else autoWake()
}
window.addEventListener("storage",event=>{
  if(event.key===memoryKey || event.key===null){
    forgetConversation()
    if(memoryPanel.open) renderMemories()
  }
})
