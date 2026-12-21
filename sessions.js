// Foreground transcripts stay in the current WebView profile. Never sent with chat.
const conversations=(()=>{
  const get=id=>document.getElementById(id)
  const panel=get("historyPanel"),opt=get("saveHistory"),box=get("historyQuery")
  const list=get("historyList"),status=get("historyCount")
  const key="niko.transcripts.v2",setting="niko.saveHistory"
  let current=null
  const fresh=()=>{current=null}
  function read(){
    const rows=JSON.parse(localStorage.getItem(key)||"[]")
    if(!Array.isArray(rows))throw Error()
    return rows
  }
  function fail(){
    status.textContent="Local history unavailable. Check storage or delete old sessions."
  }
  function add(q,a){
    if(!opt.checked||!q||!a)return
    try{
      const rows=read(),now=Date.now()
      let row=rows.find(x=>x.id===current)
      if(!row||now-row.at>1800000){
        current=crypto.randomUUID()
        row={id:current,turns:[]}
      }
      row.at=now
      row.turns.push({q:q.slice(0,1000),a:a.slice(0,2400)})
      row.turns=row.turns.slice(-40)
      localStorage.setItem(key,JSON.stringify([row,...rows.filter(x=>x.id!==current)].slice(0,30)))
      if(panel.open)draw()
    }catch{fail()}
  }
  function node(parent,tag,text){
    const el=document.createElement(tag)
    el.textContent=text
    parent.append(el)
    return el
  }
  function confirmDelete(b,act){
    const label=b.textContent
    if(label==="Confirm delete"){act();return}
    b.textContent="Confirm delete"
    setTimeout(()=>{if(b.textContent==="Confirm delete")b.textContent=label},3500)
  }
  function draw(){
    list.replaceChildren()
    try{
      const query=box.value.trim().toLowerCase(),all=read()
      const rows=all.filter(row=>row.turns.some(t=>(t.q+" "+t.a).toLowerCase().includes(query)))
      status.textContent=rows.length?rows.length+" conversation"+(rows.length===1?"":"s"):query?"No matches":"No saved conversations"
      get("eraseAll").disabled=!all.length
      for(const row of rows){
        const thread=node(list,"details","")
        const label=node(thread,"summary",row.turns[0].q.slice(0,90))
        node(label,"time",new Date(row.at).toLocaleString()+" / "+row.turns.length+(row.turns.length===1?" turn":" turns"))
        for(const t of row.turns){
          const item=node(thread,"article","")
          node(item,"strong",t.q)
          item.append(document.createTextNode(t.a))
        }
        const del=node(thread,"button","Delete conversation")
        del.onclick=()=>confirmDelete(del,()=>{
          try{
            localStorage.setItem(key,JSON.stringify(read().filter(x=>x.id!==row.id)))
            if(current===row.id)fresh()
            draw()
          }catch{fail()}
        })
      }
    }catch{fail()}
  }
  try{opt.checked=localStorage.getItem(setting)==="true"}catch{fail()}
  opt.onchange=()=>{
    fresh()
    try{localStorage.setItem(setting,String(opt.checked));draw()}catch{opt.checked=false;fail()}
  }
  get("historyButton").onclick=()=>{
    if(recording){
      recording.paused=true
      recording.listening=false
      if(recording.track)recording.track.enabled=false
    }
    get("startFresh").disabled=input.disabled||!!source
    box.value=""
    draw()
    panel.showModal()
  }
  box.oninput=draw
  get("eraseAll").onclick=e=>confirmDelete(e.currentTarget,()=>{
    try{
      localStorage.removeItem(key)
      fresh()
      get("eraseAll").textContent="Delete all"
      draw()
    }catch{fail()}
  })
  get("startFresh").onclick=()=>{
    forgetConversation()
    clearCaptionStyle()
    caption.textContent="Ready for a new conversation."
    panel.close()
  }
  get("historyDone").onclick=()=>panel.close()
  panel.onclose=()=>{
    list.replaceChildren()
    box.value=""
    get("eraseAll").textContent="Delete all"
    if(recording?.paused){
      recording.paused=false
      if(!input.disabled&&!recording.transcribing)resumeListening(recording)
    }else autoWake()
  }
  return {add,fresh,panel}
})()
