"""Local routines. Validate every step before dispatching fixed commands."""
import re
import sqlite3
import subprocess
import threading, secrets, time
from datetime import datetime
import desktop
import proactive
import schedule_local as schedule

_running = threading.Lock()
starter = "Open Spotify, set a timer for 45 minutes, then show my reminders"
name_pattern = r"[a-z0-9]+(?: [a-z0-9]+){0,4}"
separator = r"(?:\s*[,;]\s*(?:(?:and then|and|then)\s+)?|\s+(?:and then|and(?!\s+(?:\d+|[a-z]+(?: [a-z]+)?) (?:seconds?|minutes?|hours?)\b)|then)\s+|\s*\n\s*)"

def clean(text):
    return re.sub(r"[ \t]+"," ",text.strip(" .?!").lower().replace("’","'"))

def name_of(text):
    name=clean(text)
    if len(name)>36 or not re.fullmatch(name_pattern,name):
        raise ValueError("Use a name of up to five words with letters and numbers.")
    return name

def playlist(link=None):
    with schedule.store() as db:
        db.execute("create table if not exists routine_settings (key text primary key, value text not null)")
        if link is not None:
            match=re.fullmatch(r"(?:https://open\.spotify\.com/(?:intl-[a-z]{2}/)?playlist/|spotify:playlist:)([a-zA-Z0-9]{22})/?(?:\?[^ \r\n]*)?",link.strip())
            if not match: raise ValueError("Paste a Spotify playlist link, not a song or artist.")
            db.execute("insert or replace into routine_settings values('workout',?)",(match[1],))
        row=db.execute("select value from routine_settings where key='workout'").fetchone()
        if not row or not re.fullmatch(r"[A-Za-z0-9]{22}",row[0]):return None
        return row[0]

def configure_workout(link):
    saved()
    playlist(link)
    with schedule.store() as db:
        db.execute("insert or ignore into routines values('workout','Open workout playlist')")
    return saved()

def step(text):
    if re.fullmatch(r"(?:open|launch) (?:my )?work ?out playlist",text):
        target=playlist()
        return ("playlist",target) if target else None
    key=desktop.identify(text)
    if key in schedule.ACTIONS | {"cpu","volume"}:
        return ("desktop",key)
    if re.fullmatch(r"(?:show|list|read)(?: me)?(?: my| the)? (?:reminders?|schedule|timers?)",text):
        return ("schedule",text.replace("read ","list ",1))
    timer=re.fullmatch(r"(?:set|start|create)(?: me)? (?:a |an )?(?:timer for (.+)|(.+) timer)",text)
    if timer:
        duration=(timer[1] or timer[2]).replace("-"," ")
        if re.fullmatch(r"[a-z0-9 ]+ (?:seconds?|secs?|minutes?|mins?|hours?|hrs?)",duration):
            try:
                schedule.parse_time(duration,datetime.now())
                return ("schedule","set a timer for "+duration)
            except (ValueError,OverflowError,KeyError,OSError):
                pass
    return None

def plan(text,study=False):
    parts=re.split(separator,clean(text))
    if not 1<=len(parts)<=8:
        raise ValueError("Use up to eight steps per routine.")
    result=[]
    for index,part in enumerate(parts,1):
        item=step(part.strip(" .?!"))
        if not item:
            raise ValueError(f"I couldn't match step {index}. Nothing ran. Check the examples in Routines.")
        if study and item[0]=="schedule" and "reminder" in item[1]:
            item=("briefing","list reminders")
        result.append(item)
    return result

def saved():
    with schedule.store() as db:
        if not db.execute("select 1 from sqlite_master where type='table' and name='routines'").fetchone():
            db.execute("create table routines(name text primary key, steps text not null)")
            db.execute("insert into routines values('study',?)",(starter,))
        return dict(db.execute("select name,steps from routines order by name"))

def manage(op,name="",steps=""):
    items=saved()
    if op=="list":return items
    name=name_of(name)
    if op=="save":
        if not steps.strip() or len(steps)>700:
            raise ValueError("Enter up to 700 characters of steps.")
        plan(steps)
        with schedule.store() as db:
            db.execute("insert or replace into routines values(?,?)",(name,steps.strip()))
    elif op=="delete":
        with schedule.store() as db:
            db.execute("delete from routines where name=?",(name,))
    else:
        raise ValueError("Unknown routine action.")
    if op=="delete" and name in proactive.MODES:
        proactive.state(dict(op="forget",key=name))
    return saved()

def reminder_briefing(now=None):
    now=now or datetime.now()
    with schedule.store() as db:
        jobs=db.execute("select * from jobs where kind='reminder' order by due,id").fetchall()
    if not jobs:
        return "You have no reminders scheduled."
    lines=["You have one reminder." if len(jobs)==1 else f"You have {len(jobs)} reminders."]
    for job in jobs:
        due=datetime.fromtimestamp(job["due"])
        days=(due.date()-now.date()).days
        day={0:"today",1:"tomorrow"}.get(days,due.strftime("%A, %B ")+str(due.day))
        if days not in (0,1) and due.year!=now.year:
            day+=f", {due.year}"
        clock=due.strftime("%I:%M %p" if due.minute else "%I %p").lstrip("0")
        when=f"{day} at {clock}"
        if job["status"] or due<=now:
            when="due now" if day=="today" and (now-due).total_seconds()<60 else "due "+when
        repeat={"daily":", every day","weekdays":", every weekday"}.get(job["repeat"],"")
        label=" ".join(job["label"].split()).rstrip(".")
        lines.append(f"{label[:1].upper()+label[1:]}, {when}{repeat}.")
    return "\n".join(lines)

def run(commands,mode=None):
    if not _running.acquire(blocking=False):
        return "Another routine is running. Please try again shortly."
    replies=[]
    try:
        for i,(kind,value) in enumerate(commands,1):
            try:
                if kind=="already" or (kind=="desktop" and value=="spotify" and mode and spotify_visible()):
                    replies.append("Spotify is already open.")
                    continue
                if kind=="briefing":
                    replies.append(reminder_briefing())
                    continue
                if kind=="playlist":
                    if not re.fullmatch(r"[a-zA-Z0-9]{22}",value):
                        return "Stopped. Invalid playlist."
                    desktop.os.startfile("spotify:playlist:"+value)
                    answer="Opening your workout playlist in Spotify."
                else:
                    answer=desktop.execute(value) if kind=="desktop" else schedule.command(value,study=mode=="study")
            except (OSError,subprocess.SubprocessError,sqlite3.Error,RuntimeError):
                answer=None
            if not answer or re.search(r"couldn.t|nothing was scheduled|unable to|failed",answer,re.I):
                replies.append(f"Stopped at step {i}. "+(answer or "That action failed."))
                break
            replies.append(answer)
        return " ".join(replies)
    finally:
        _running.release()

def announce(command):
    kind,value=command
    if kind=="already":return "Spotify is already open."
    if kind=="playlist": return "Opening your workout playlist in Spotify."
    if kind=="desktop":
        return {"spotify":"Opening Spotify.", "close_spotify":"Closing Spotify.",
                "code":"Opening Visual Studio Code.", "downloads":"Opening Downloads.",
                "up":"Raising the volume by one step.", "down":"Lowering the volume by one step.",
                "cpu":"Checking CPU usage.", "volume":"Checking your volume."}[value]
    if value.startswith("set a timer for "):
        return "Starting a timer for "+value.removeprefix("set a timer for ")+"."
    if "reminder" in value: return "Checking your reminders."
    if "timer" in value: return "Checking your timers."
    return "Checking your schedule."

# Only the server retains the validated plan. Each acknowledgement is single-use.
_gate=threading.Lock()
_pending={}

def spotify_visible():
    import ctypes as c
    from ctypes import wintypes as w
    import psutil
    windows=c.WinDLL("user32")
    callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    found=False
    @callback
    def check(hwnd,_):
        nonlocal found
        handle=w.HWND(hwnd)
        if windows.IsWindowVisible(handle) and windows.GetWindowTextLengthW(handle):
            pid=w.DWORD()
            windows.GetWindowThreadProcessId(handle,c.byref(pid))
            try:found=psutil.Process(pid.value).name().lower()=="spotify.exe"
            except psutil.Error:pass
        return not found
    windows.EnumWindows(check,0)
    return found

def queue(commands,index,mode,started):
    if commands[0]==("desktop","spotify") and spotify_visible():
        commands=[("already","spotify"),*commands[1:]]
    token=secrets.token_urlsafe(24)
    _pending[token]=(time.monotonic()+90,commands,index,mode,started)
    return dict(ticket=token,answer=announce(commands[0]),scheduled=True)

def begin(commands,mode=None):
    with _gate:
        for key in list(_pending):
            if _pending[key][0]<time.monotonic(): del _pending[key]
        if _pending or _running.locked():
            return dict(answer="Another routine is running. Please try again shortly.",scheduled=True)
        return queue(commands,1,mode,time.time())

def advance(token,cancel=False):
    if isinstance(token,str) and token.startswith("goal_"):
        import agentic
        return agentic.advance(token,cancel)
    with _gate:
        entry=_pending.pop(token,None)
        if cancel: return {}
        if not entry or entry[0]<time.monotonic():
            return dict(result="This step expired. Check your schedule before trying again.")
        _,commands,index,mode,started=entry
        kind,value=commands[0]
        answer=run(commands[:1],mode)
        if answer.startswith(("Stopped at step","Another routine")):
            return dict(result=answer.replace("Stopped at step 1.",f"Stopped at step {index}."))
        response=queue(commands[1:],index+1,mode,started) if len(commands)>1 else {}
        if not response and not answer.startswith("Stopped."):
            proactive.record(mode,started)
        if kind=="briefing" or value in ("cpu","volume","up","down","close_spotify") or (kind=="schedule" and not value.startswith("set a timer")):
            if answer=="There are no matching items." and "reminder" in value:
                answer="You have no reminders scheduled."
            response["result"]=answer
        return response

def launch(commands,name,narrate):
    mode=name if name in proactive.MODES else None
    if narrate:return begin(commands,mode)
    started=time.time()
    answer=run(commands,mode)
    if not answer.startswith(("Stopped","Another routine")) and "Stopped at step" not in answer:
        proactive.record(mode,started)
    return answer

def mode_request(text):
    """Match complete requests, never isolated words inside questions."""
    q=re.sub(r"[,!.?\s-]+"," ",clean(text).replace("'","")).strip()
    q=re.sub(r"^(?:(?:okay|ok|um|uh|hey|niko|nico|please|go ahead and|(?:can|could|would|will) you) )+","",q)
    q=re.sub(r"(?: (?:please|for me|now|right now|thanks|niko))+$","",q)
    if q in ("open my workout playlist","open workout playlist"):
        return "workout"
    q=re.sub(r"^(?:would|do) you mind (?:starting|activating|turning on|setting up) ","start ",q)
    target=(r"(?:(?:my|the|a|some) )?"
            r"(work ?out|working out|gym|exercise|exercising|study|studying|"
            r"home ?work|(?:do|doing) (?:my |some )?home ?work)")
    action=(r"(?:start(?: up)?|begin|activate|launch|run|enable|turn on|put on|"
            r"switch (?:on|to|into)|go (?:in|into|to)|enter|open|"
            r"put (?:me|us|it|my computer) (?:in|into)|set (?:it |me )?to|"
            r"set up my (?:computer|pc) for|(?:set ?up|set (?:me|my computer|my pc|everything) up|"
            r"get (?:me|my computer|my pc|everything) ready)(?: for| to)?|get ready for|kick off)")
    ready=(r"(?:lets|let us|time to|time for|its time (?:to|for)|"
           r"(?:im|i am) (?:ready|about) (?:to|for)|i (?:want|need) to|lets start|"
           r"lets get ready to|lets do|lets get into|im going to|i am going to|"
           r"i wanna|im gonna|help me|lets hit|im heading to|can we start|can we)")
    q=re.sub(r" (?:go to|hit) the gym$"," exercise",q)
    q=re.sub(r"^lets get a work ?out in$","lets work out",q)
    match=(re.fullmatch(target+r" (?:mode|routine|session|time)(?: on)?",q)
           or re.fullmatch(r"(?:turn|switch|put) "+target+r" (?:mode |routine )?on",q)
           or re.fullmatch(r"(?:"+action+"|"+ready+") "+target+r"(?: mode| routine| session| time)?",q))
    if match:
        return "study" if re.search("stud|home",match[1]) else "workout"

def respond(question,narrate=False):
    q=clean(question)
    q=re.sub(r"^(?:(?:can|could|would) you )?(?:please )?","",q).removesuffix(" please")
    if q in ("list my routines","show my routines","what are my routines"):
        names=list(saved())
        return "Your routines are "+", ".join(names)+"." if names else "No saved routines yet."
    q=re.sub(r"^(?:hey[ ,]+)?ni[ck]o[ ,]+","",q)
    if re.fullmatch(r"(?:read|list|show|tell me)(?: me)? all (?:of )?(?:my |the )?reminders(?: out loud)?",q):
        commands=[("briefing","list reminders")]
        return begin(commands) if narrate else run(commands)
    prefs=re.fullmatch(r"(?:what are my|show my|read my) (study|home ?work|work ?out) (?:preferences|settings)",q)
    if prefs:
        name="workout" if prefs[1].startswith("work") else "study"
        steps=saved().get(name)
        if not steps:return "That routine is not set up yet."
        return f"Your {name} routine is set to {steps[:1].lower()+steps[1:].rstrip('.')}."
    name=None
    mode=mode_request(question)
    if mode:
        q="run "+mode+" routine"
    m=re.fullmatch(r"(?:start|run|begin|activate) (?:my |the )?("+name_pattern+r") routine",q)
    if m or re.fullmatch(r"run (?:my )?"+name_pattern,q):
        name=m[1] if m else q.removeprefix("run ").removeprefix("my ")
        steps=saved().get(name)
        if steps is None:
            return "I couldn't find that routine." if m else None
    else:
        parts=re.split(separator,q)
        if len(parts)<2 or not step(parts[0]): return None
        steps=q
    try:
        commands=plan(steps,study=name=="study")
        return launch(commands,name,narrate)
    except ValueError as err:
        return str(err)
