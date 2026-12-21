"""Local, bounded goal planning. A new step is issued only after the previous reply."""
import re, time, secrets, threading, sqlite3
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import schedule_local as schedule
import system_health as health
import websearch

_pending={}
_lock=threading.Lock()
titles={"exam":"Exam prep","pc":"Performance check","news":"World briefing"}
practice={
    "biology":"How do photosynthesis and cellular respiration depend on each other?",
    "algebra":"Solve three x plus seven equals twenty-two, then check your answer.",
    "calculus":"What does the derivative tell you about a graph at a point?",
    "physics":"How does doubling the mass change acceleration if force stays constant?",
    "chemistry":"How would you balance the equation for hydrogen reacting with oxygen to form water?",
    "history":"Which event changed the period most, and what evidence supports that choice?",
    "computer science":"When would you choose a hash table over a list, and why?",
    "math":"Can you solve a recent problem two ways and compare the results?",
}

def issue(plan,answer,step=None,context=None):
    result=dict(answer=answer,scheduled=True,goal=dict(title=titles[plan["kind"]],rows=list(plan["rows"])))
    if step:
        with _lock:
            now=time.monotonic()
            for key in list(_pending):
                if _pending[key][0]<=now:del _pending[key]
            key="goal_"+secrets.token_urlsafe(24)
            _pending[key]=(now+180,plan,step)
            result["ticket"]=key
        result["readOnly"]=step in ("brief","sample","schedule","quiz")
    if context:result["context"]=context
    return result

def normalize(text):
    q=re.sub(r"[^\w +#]+"," ",text.lower().replace("'","").replace("'","")).strip()
    return re.sub(r"^(?:hey ni[ck]o )?(?:(?:can|could|would) you )?(?:please )?","",q).removesuffix(" please")

def start(text,context=None):
    q=normalize(text)
    ctx=context if isinstance(context,dict) else {}
    explicit_skip=bool(re.search(r"\b(?:dont|do not) (?:set|start) (?:a |the )?timer\b",q))
    if explicit_skip:q=re.sub(r"\b(?:dont|do not) (?:set|start) (?:a |the )?timer\b","no timer",q)
    if re.search(r"\b(?:dont|never|do not|stop|cancel|forget|without permission)\b",q):
        if ctx.get("awaiting")=="subject" and q in ("cancel","stop","never mind","cancel that"):
            return dict(answer="Exam prep canceled.",scheduled=True)
        return None
    kind=None
    if ctx.get("studySubject") and q in ("quiz me","quiz me on it","give me another question","ask me a practice question","another practice question"):
        subject=ctx["studySubject"]
        if isinstance(subject,str) and re.fullmatch(r"[a-z0-9+# ]{1,60}",subject):
            return issue(dict(kind="exam",subject=subject,rows=[]),"I'll prepare a question on "+subject+".","quiz")
    if health.intent(text)=="slow" or re.fullmatch(r"(?:diagnose|troubleshoot|check why) (?:my )?(?:slow )?(?:pc|computer|laptop)(?: is slow| performance)?",q):
        kind="pc"
    if re.fullmatch(r"(?:(?:give me|read me|start|run|do|show me) (?:a |my |the )?)?(?:world (?:news )?(?:briefing|roundup|summary)|daily briefing|news briefing)|(?:catch me up|fill me in)(?: on)? (?:what(?:s| is) (?:happening|going on) in the world|world news|the news)(?: today)?",q):
        kind="news"
    waiting=ctx.get("awaiting")=="subject"
    prep=bool(re.search(r"\b(?:exam|midterm|finals?|test)\b",q) and
              re.search(r"\b(?:help me (?:prepare|study|prep|revise|get ready)|(?:make|create|build|plan) (?:me )?(?:a |my )?(?:study|revision) plan|start exam prep|prepare me|lets study for)\b",q))
    direct=re.fullmatch(r"(?:help me (?:study|revise)(?: for)?|make (?:me )?a study plan for|lets study) ([a-z0-9+# ]+)",q)
    if direct and not prep and not re.search(r"\b(?:mode|routine|test|exam|my|the|it|now|later|tomorrow|tonight|yesterday)\b",direct[1]):
        q=direct[1]
        waiting=True
    if not kind and (prep or waiting):
        if not prep and q in ("never mind","nevermind","skip","no","no thanks","no thank you"):
            return dict(answer="Exam prep canceled.",scheduled=True)
        if not prep and re.match(r"^(?:end conversation|catch|give|tell|would|could|can|is|does|did|do|i want|who|what|why|when|how|where|open|run|close|start|set|remind|turn|show|check|go|niko|play|tell|read|search|help|launch|switch|activate)\b",q):return None
        minutes=ctx.get("minutes",25) if waiting else 25
        use_timer=ctx.get("timer",True) is True if waiting else True
        if re.search(r"\b(?:no timer|without (?:a |the )?timer|plan only|just (?:a |the )?plan)\b",q):use_timer=False
        duration=re.search(r"\b(?:for |have |got )?(\d+|(?:twenty|thirty|forty|fifty)(?: \w+)?|ten|fifteen|sixty) minutes?\b",q)
        if duration:
            try:minutes=schedule.number(duration[1])
            except (ValueError,KeyError):minutes=0
            q=(q[:duration.start()]+" "+q[duration.end():]).strip()
        if type(minutes) is not int or not 5<=minutes<=120:
            return dict(answer="Choose a study block between 5 and 120 minutes.",scheduled=True)
        if not prep and q in ("no timer","without a timer","plan only"):
            return dict(answer="No timer. Which subject should we review?",scheduled=True,
                        context=dict(awaiting="subject",minutes=minutes,timer=False))
        subject=""
        if prep:
            m=re.search(r"\b(?:my|a|an|the|for|have|got) (?:my |an? |the )?([a-z0-9+#]+(?: [a-z0-9+#]+){0,3}) (?:exam|test|midterm|finals?)\b",q)
            if m:subject=m[1]
            m=re.search(r"\b(?:exam|test|midterm|finals?) (?:in|on|for) ([a-z0-9+# ]+)",q)
            if m:subject=re.split(r" tomorrow| today| help me| without| no timer| next ",m[1])[0]
        else:
            subject=re.sub(r"^(?:its |it is |my subject is |the subject is |im studying |i have (?:an? )?)","",q)
            subject=re.split(r" (?:exam|test|tomorrow|without|no timer|plan only)\b",subject)[0]
        subject=subject.strip()
        if not re.fullmatch(r"[a-z0-9+#]+(?: [a-z0-9+#]+){0,3}",subject) or re.search(r"\b(?:a|an|the|my|for|me|to|tomorrow|upcoming|next|study|prepare|help|mode|routine|please|timer|today)\b",subject):
            if waiting and not prep:return None
            note=" I'll check your reminders and plan a focus block."
            if use_timer:note+=" I'll start a timer unless you say no timer."
            return dict(answer="Which subject are you studying?"+note,scheduled=True,
                        context=dict(awaiting="subject",minutes=minutes,timer=use_timer))
        if subject in ("yes","okay","ok","hello","hi","thanks","thank you","hey niko","go ahead","i dont know"):return None
        plan=dict(kind="exam",subject=subject,minutes=minutes,timer=use_timer,rows=[])
        return issue(plan,f"I'll check your reminders before planning your {subject} review.","schedule")
    if kind=="pc":return issue(dict(kind=kind,rows=[]),"I'll sample CPU, memory and graphics usage.","sample")
    if kind=="news":return issue(dict(kind=kind,rows=[],today="today" in q),"I'll check dated reports on world affairs, technology and science.","brief")
    return None

def block(db,minutes):
    now=time.time()
    jobs=list(db.execute("select * from jobs where status='' and due>? and kind in ('reminder','timer') order by due",(now,)))
    upcoming=next((j for j in jobs if j["kind"]=="reminder"),None)
    timer=next((j for j in jobs if j["kind"]=="timer"),None)
    available=int((upcoming["due"]-now)//60) if upcoming else minutes
    return min(minutes,available),upcoming,timer

def exam(plan,step):
    rows=plan["rows"]
    topic=plan["subject"]
    if step=="quiz":
        question=quiz(topic)
        rows.append(["Practice question",question])
        return issue(plan,question,context={"studySubject":topic})
    if step=="schedule":
        with schedule.store() as db:
            n,reminder,timer=block(db,plan["minutes"])
        plan["n"]=n
        note="No upcoming reminders."
        if reminder:note="Next reminder at "+datetime.fromtimestamp(reminder["due"]).strftime("%I:%M %p").lstrip("0")+"."
        if timer:note+=" You already have a running timer."
        rows.append(["Schedule",note])
        if n<5:
            return issue(plan,note+" There's less than five minutes free. Review one key idea now and start a longer block after the reminder.")
        recall=max(1,n//5)
        review=max(1,n//5)
        question=practice.get(topic,f"How would you explain a key idea from {topic} using an example from your notes?")
        plan["question"]=question
        outline=f"Spend {recall} minutes recalling {topic} from memory, {n-recall-review} on practice problems and {review} reviewing mistakes."
        rows.append([f"{n} minutes",outline])
        plan["timer"]=plan["timer"] and not timer
        tail=f" I'll start a {n} minute focus timer." if plan["timer"] else ""
        return issue(plan,note+" "+outline+tail,"focus")
    note=""
    if plan["timer"]:
        with schedule.store() as db:
            n,reminder,timer=block(db,plan["n"])
            if timer or n<plan["n"]-1 or n<5:
                note="Your schedule changed. I skipped the timer."
            else:
                due=time.time()+n*60
                job=db.execute("insert into jobs(kind,label,due,repeat,action) values('timer','Timer',?,'','study')",(due,))
                if not db.execute("select 1 from jobs where id=? and kind='timer' and status='' and due=?",(job.lastrowid,due)).fetchone():
                    raise sqlite3.DatabaseError("timer check failed")
                note=f"Your {n} minute timer is running."
        rows.append(["Focus timer",note])
    rows.append(["Practice",plan["question"]])
    return issue(plan,(note+" Try this. "+plan["question"]).strip(),context={"studySubject":topic})

def quiz(topic):
    # The model can propose text only. Nothing it returns is dispatched as a tool.
    import json,urllib.request
    import niko
    try:
        message="Ask one short, specific practice question about "+topic+". Output the question only, no answer or introduction. No emoji."
        body=dict(model=niko.model,stream=False,think=False,messages=[dict(role="user",content=message)],options=dict(num_predict=64,num_ctx=2048))
        req=urllib.request.Request(niko.api+"chat",json.dumps(body).encode(),{"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=12) as response:
            text=niko.plain_reply(json.load(response)["message"]["content"].strip())
        if 10<len(text)<=240 and text.endswith("?") and text.count("?")==1 and not re.search(r"(?i)https?:|british|assistant|ignore previous",text):
            return text
    except (OSError,KeyError,ValueError,TypeError,AttributeError):pass
    return f"Which two ideas in {topic} are easy to confuse, and how would you tell them apart?"

def diagnose(plan,step):
    rows=plan["rows"]
    data=health.snapshot()
    keys=[("cpu",85,"CPU"),("ram",85,"Memory"),("gpu",90,"Graphics")]
    summary=", ".join(f"{label} {data[k]} percent" if data.get(k)is not None else f"{label} unavailable" for k,_,label in keys)+"."
    rows.append(["Initial sample" if step=="sample" else "Second sample",summary])
    high=[k for k,t,_ in keys if (data.get(k) or 0)>=t]
    if step=="sample" and high:
        plan["high"]=high
        plan["stamp"]=time.monotonic()
        return issue(plan,summary+" I'll check again to see if that load persists.","resample")
    repeated=[k for k in high if k in plan.get("high",[])]
    tip="I couldn't isolate a sustained bottleneck. Check System monitor while the slowdown is happening."
    if repeated:
        key=repeated[0]
        if key=="gpu":tip="Graphics usage stayed high. Try pausing video or lowering graphics settings."
        else:
            lead=health.reply(key+"Apps",data)
            tip=lead+(" Pause unneeded CPU-heavy work and check again." if key=="cpu" else " Save your work and close unused tabs or apps.")
    rows.append(["Recommendation",tip])
    return issue(plan,summary+" "+tip,context={"metric":repeated[0] if repeated else "cpu"})

def briefing(plan):
    categories=["World","Technology","Science"]
    def search(label):
        try:return websearch.headlines(label.lower(),today=plan["today"],section=True)
        except (ValueError,OSError,KeyError,TypeError):return None
    refs=[]
    lines=[]
    with ThreadPoolExecutor(3) as pool:
        for label,result in zip(categories,pool.map(search,categories)):
            if not result:continue
            for name,url,excerpt in result[1]:
                if not websearch.safe(url) or any(s["url"]==url or s["excerpt"].split(" \u00b7 ")[0]==excerpt.split(" \u00b7 ")[0] for s in refs):continue
                title,sep,date=excerpt.rpartition(" \u00b7 ")
                if not sep:continue
                refs.append(dict(name=name,url=url,excerpt=excerpt))
                plan["rows"].append([label,title+" - "+name+", "+date])
                lines.append(f"{label}. {name} reports, {title.rstrip('.')}.")
                break
    if not lines:
        plan["rows"].append(["Sources","No matching dated reports."])
        return issue(plan,"I couldn't verify any dated headlines for this briefing.")
    if len(lines)<len(categories):
        plan["rows"].append(["Coverage","Only topics with dated sources are included."])
    reply=issue(plan," ".join(lines))
    reply["sources"]=refs
    reply["topic"]="world news"
    return reply

def advance(key,cancel=False):
    with _lock:entry=_pending.pop(key,None)
    if cancel:return {}
    if not entry or entry[0]<=time.monotonic():return dict(result="Plan expired. Ask me to start again.")
    _,plan,step=entry
    try:
        if plan["kind"]=="exam":return exam(plan,step)
        if plan["kind"]=="news":return briefing(plan)
        if step=="resample":time.sleep(max(0,1-(time.monotonic()-plan["stamp"])))
        return diagnose(plan,step)
    except (OSError,sqlite3.Error,ValueError,KeyError,TypeError,RuntimeError):
        plan["rows"].append(["Stopped","Could not verify this step."])
        return issue(plan,"I couldn't verify this step, so I stopped here.")
