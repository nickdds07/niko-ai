"""Local Windows scheduler. Only explicit desktop tasks can execute actions."""
from datetime import datetime, timedelta
import re, sqlite3, threading, time, winsound
from pathlib import Path
from contextlib import contextmanager
import desktop

DB = Path(__file__).with_name(".niko-schedule.sqlite")
ACTIONS = {"spotify","close_spotify","code","downloads","up","down"}
guard = threading.Lock()

@contextmanager
def store():
    with guard:
        db=sqlite3.connect(DB)
        db.row_factory=sqlite3.Row
        try:
            with db:
                db.execute("""create table if not exists jobs(
                    id integer primary key autoincrement, kind text, label text, due real,
                    repeat text, action text, status text default '')""")
                yield db
        finally:
            db.close()

nums = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty".split(),[*range(21),30,40,50,60]))
def number(s):
    if s.isdigit(): return int(s)
    parts=s.split()
    if s in ("a","an"): return 1
    if len(parts)==1: return nums[s]
    if len(parts)==2 and nums[parts[0]]>=20 and 0<nums[parts[1]]<10:
        return nums[parts[0]]+nums[parts[1]]
    raise ValueError()

def next_day(when,repeat):
    when+=timedelta(days=1)
    while repeat=="weekdays" and when.weekday()>4: when+=timedelta(days=1)
    return when

def parse_time(s,now):
    s=s.strip(" ,").lower().replace("-"," ")
    s=re.sub(r"^for ","",s)
    if re.search(r"\b(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?)$",s):
        s=s.removeprefix("in ")
        total=0
        while s:
            m=re.match(r"^([a-z0-9 ]+?) (sec(?:ond)?|min(?:ute)?|h(?:ou)?r|day)s?\b",s)
            if not m: raise ValueError()
            total+=number(m[1])*dict(s=1,m=60,h=3600,d=86400)[m[2][0]]
            s=s[m.end():].lstrip(" ,").removeprefix("and ")
        if not 1<=total<=366*86400: raise ValueError()
        return datetime.fromtimestamp(now.timestamp()+total),""
    repeat=""
    for word,rule in (("every day","daily"),("daily","daily"),("every weekday","weekdays"),("weekdays","weekdays")):
        if word in s:
            repeat=rule
            s=s.replace(word,"").strip()
            break
    tomorrow="tomorrow" in s
    today="today" in s
    if tomorrow and today: raise ValueError()
    s=re.sub(r"\b(?:at|today|tomorrow)\b","",s).strip().replace(".","")
    s=re.sub(r"([ap]) m$",r"\1m",s)
    s=re.sub(r"(\d{1,2}) (?:in the morning|this morning)$",r"\1 am",s)
    s=re.sub(r"(\d{1,2}) (?:in the afternoon|in the evening|tonight)$",r"\1 pm",s)
    s=s.replace("noon","12 pm").replace("midnight","12 am")
    m=re.fullmatch(r"(\d{1,2}|[a-z]+)(?::(\d\d))?\s*([ap])?\s*(?(3)m)",s)
    if not m: raise ValueError()
    h=number(m[1])
    if m[3]:
        if not 1<=h<=12: raise ValueError()
        h=h%12+12*(m[3]=="p")
    elif not m[2]: raise ValueError()
    when=now.replace(hour=h,minute=int(m[2] or 0),second=0,microsecond=0)
    if tomorrow: when+=timedelta(days=1)
    if when<=now:
        if today: raise ValueError()
        when=next_day(when,repeat)
    if repeat=="weekdays" and when.weekday()>4: when=next_day(when,repeat)
    if datetime.fromtimestamp(when.timestamp())!=when: raise ValueError()
    return when,repeat

def describe(job):
    stamp=datetime.fromtimestamp(job["due"]).strftime("%a %b %d at %I:%M:%S %p")
    return job["label"]+", "+stamp+(" "+job["repeat"] if job["repeat"] else "")

def command(question,now=None,study=False):
    now=now or datetime.now()
    q=re.sub(r"\s+"," ",question.strip(" .?!"))
    q=re.sub(r"^(?:(?:hey )?ni[ck]o[ ,]+)?(?:(?:can|could|would) you )?(?:please )?","",q,flags=re.I)
    q=re.sub(r" please$","",q,flags=re.I)
    m=re.fullmatch(r"(show|list|what are|cancel|stop|dismiss|snooze)(?: me)?(?: my| the| all)? (schedule|timer|reminder|alarm|task|scheduled task)s?",q,re.I)
    if m:
        verb,kind=[v.lower() for v in m.groups()]
        with store() as db:
            jobs=[j for j in db.execute("select * from jobs order by due") if kind=="schedule" or j["kind"]==kind.removeprefix("scheduled ")]
            if verb in ("show","list","what are"):
                return ("You have "+str(len(jobs))+" scheduled. "+describe(jobs[0])) if jobs else "There are no matching items."
            if verb in ("dismiss","stop","snooze") and any(j["status"] for j in jobs):
                jobs=[j for j in jobs if j["status"]]
            if not jobs: return "There are no matching items."
            if len(jobs)>1: return "Choose the item in Schedule so I know which one you mean."
            return change(db,jobs[0],"snooze" if verb=="snooze" else "remove")
    q=re.sub(r"^(?:set|start(?=.*timer)|create|add)(?: me)? (?:an? |my )?","",q,flags=re.I)
    q=re.sub(r"^(?:a |an )?(?:alarm|timer|reminder) for me ",lambda m:m[0].replace(" for me "," "),q,flags=re.I)
    action=""
    try:
        if (m:=re.fullmatch(r"(.+?) timer",q,re.I)) or (m:=re.fullmatch(r"timer (.+)",q,re.I)):
            kind,label,spec="timer","Timer",m[1]
            if study:action="study"
        elif (m:=re.fullmatch(r"(?:alarm|wake me up) (.+)",q,re.I)):
            kind,label,spec="alarm","Alarm",m[1]
        elif (m:=re.fullmatch(r"(remind me|reminder|schedule(?: a task)?|task) (.+)",q,re.I)):
            kind="reminder" if m[1].lower().startswith("remind") else "task"
            body=re.sub(r"^to ","",m[2],flags=re.I)
            parts=re.split(r" to ",body,maxsplit=1,flags=re.I)
            if len(parts)==2 and re.match(r"^(?:in|for|at|every|today|tomorrow|daily|weekdays)\b",parts[0],re.I):
                spec,label=parts
            else:
                label,spec=re.split(r" (?=(?:in \w+(?: \w+)? (?:sec|min|hour|hr|day)|at (?:\d|noon|midnight|\w+ [ap])|tomorrow|today|every day|every weekday|daily|weekdays|for \d))",body,maxsplit=1,flags=re.I)
        elif (m:=re.fullmatch(r"(.+?) ((?:in|at|tomorrow|every|daily|weekdays) .+)",q,re.I)) and desktop.identify(m[1]):
            kind,label,spec="task",m[1],m[2]
        elif re.search(r"^(?:alarm|wake me up|remind me|reminder|timer|schedule|task)\b|\btimer$|^(?:cancel|stop|dismiss|snooze).*\b(?:alarm|timer|reminder|task)s?\b",q,re.I):
            raise ValueError()
        else: return None
        if kind=="task":
            action=desktop.identify(label)
            if action not in ACTIONS: return "I can schedule Spotify, VS Code, Downloads or a volume step. For anything else, ask for a reminder."
            label=desktop.actions[action][0]
        if not label.strip() or len(label)>180: raise ValueError()
        when,repeat=parse_time(spec,now)
    except (KeyError,ValueError,OverflowError):
        return "Nothing was scheduled. Try a timer for five minutes, or give a time like 7 AM or 18:30."
    with store() as db:
        db.execute("insert into jobs(kind,label,due,repeat,action) values(?,?,?,?,?)",(kind,label,when.timestamp(),repeat,action))
    if kind=="timer":
        duration=re.sub(r"^(?:for|in) ","",spec,flags=re.I).replace("-"," ")
        duration=re.sub(r"\b(?!one |1 |a |an )(\w+) (second|minute|hour|day)$",r"\1 \2s",duration,flags=re.I)
        return "Timer set for "+duration+"."
    return ("Reminder to " if kind=="reminder" else "")+label+" set for "+when.strftime("%A at %I:%M:%S %p" if when.second else "%A at %I:%M %p")+(", "+repeat if repeat else "")+"."

def change(db,job,op):
    if op=="snooze":
        if not job["status"] or job["kind"]=="task": return "Only ringing alerts can be snoozed."
        due=time.time()+300
        if job["repeat"]:
            db.execute("insert into jobs(kind,label,due,repeat,action) values(?,?,?,'','')",(job["kind"],job["label"],due))
            db.execute("delete from jobs where id=?",(job["id"],))
        else: db.execute("update jobs set status='', due=? where id=?",(due,job["id"]))
        return "Snoozed for five minutes."
    db.execute("delete from jobs where id=?",(job["id"],))
    return "Dismissed." if job["status"] else "Cancelled."

def panel(data):
    with store() as db:
        if data.get("op") in ("remove","snooze"):
            job=db.execute("select * from jobs where id=?",(int(data["id"]),)).fetchone()
            if job: change(db,job,data["op"])
        return [dict(row) for row in db.execute("select * from jobs order by status='' asc,due")]

def tick(now):
    with store() as db:
        for job in db.execute("select * from jobs where status='' and due<=?",(now,)).fetchall():
            if job["repeat"]:
                when=datetime.fromtimestamp(job["due"])
                while when.timestamp()<=now: when=next_day(when,job["repeat"])
                db.execute("insert into jobs(kind,label,due,repeat,action) values(?,?,?,?,?)",
                           (job["kind"],job["label"],when.timestamp(),job["repeat"],job["action"]))
            status="Time's up" if job["kind"]=="timer" else "Due now"
            if job["kind"]=="timer" and job["action"]=="study":
                import proactive
                proactive.study_finished(db,job,now)
            if job["kind"]=="task":
                status="Missed. Not run."
                if now-job["due"]<=60 and job["action"] in ACTIONS:
                    try: status=desktop.execute(job["action"])
                    except Exception: status="Windows couldn't run this task."
            db.execute("update jobs set status=? where id=?",(status,job["id"]))
        return db.execute("select 1 from jobs where status!='' and kind!='task' and due>? limit 1",(now-120,)).fetchone() is not None

def run():
    last=0
    while True:
        try:
            now=time.time()
            if tick(now) and now-last>=8:
                winsound.PlaySound("SystemExclamation",winsound.SND_ALIAS|winsound.SND_ASYNC)
                last=now
        except (sqlite3.Error,OSError,RuntimeError): pass
        time.sleep(.5)
