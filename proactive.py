"""Local, quiet heads-ups. No changes to due times or desktop actions."""
from datetime import datetime, timedelta
import math
import re
import sqlite3
import time
import schedule_local as schedule

CATEGORIES=("reminder","timer","cpu","memory","battery","tray","learning","breaks")
NAMES={"learning":"Routine","breaks":"Study break","reminder":"Reminder","timer":"Timer","cpu":"CPU","memory":"Memory","battery":"Battery"}

def initialize(db):
    db.execute("""create table if not exists routine_days(
        mode text, day text, minute integer, primary key(mode,day))""")
    db.execute("create table if not exists alert_settings(key text primary key,value integer not null)")
    db.execute("""create table if not exists heads_up(
        key text primary key, category text not null, created real not null, expires real not null,
        message text not null, dismissed integer default 0)""")

def preferences(db):
    return {**dict.fromkeys(CATEGORIES,1),"until":0,**dict(db.execute("select key,value from alert_settings"))}

MODES=("study","workout")

def record(mode,now=None):
    """Only count the first completed launch on each local date."""
    if mode not in MODES:return
    stamp=datetime.fromtimestamp(time.time() if now is None else now)
    try:
        with schedule.store() as db:
            initialize(db)
            if not preferences(db)["learning"]:return
            db.execute("insert or ignore into routine_days values(?,?,?)",
                       (mode,stamp.date().isoformat(),stamp.hour*60+stamp.minute))
            db.execute("delete from heads_up where key=?",("habit:"+mode,))
    except sqlite3.Error:
        # A failed history write must never cause a routine to run twice.
        return

def distance(a,b):
    return (a-b+720)%1440-720

def profile(db,now):
    today=datetime.fromtimestamp(now).date()
    db.execute("delete from routine_days where day<?",((today-timedelta(days=27)).isoformat(),))
    available=set()
    if db.execute("select 1 from sqlite_master where type='table' and name='routines'").fetchone():
        available={row[0] for row in db.execute("select name from routines")}
    result=[]
    for mode in MODES:
        rows=list(db.execute("select day,minute from routine_days where mode=? and day<=? order by day desc",
                             (mode,today.isoformat())))
        minutes=[row[1] for row in rows]
        # Choose the densest hour, with the most recent start winning ties.
        group=max(([m for m in minutes if 0<=distance(m,start)<=60] for start in minutes),
                  key=lambda g:(len(g),-minutes.index(g[0])),default=[])
        center=None
        label=""
        if len(group)>=3:
            origin=group[0]
            center=(origin+round(sum(distance(m,origin) for m in group)/len(group)))%1440
            label=datetime(2000,1,1,center//60,center%60).strftime("%I:%M %p").lstrip("0")
        result.append(dict(mode=mode,days=len(rows),matches=len(group),minute=center,usual=label,
                           done=bool(rows and rows[0][0]==today.isoformat()),available=mode in available))
    return result

def study_finished(db,job,now):
    if job["action"]!="study" or now-job["due"]>=600:return
    initialize(db)
    prefs=preferences(db)
    if prefs["breaks"] and prefs["until"]<=now:
        db.execute("insert or replace into heads_up values('study-break','breaks',?,?,?,0)",
                   (now,job["due"]+600,"Your study timer finished. How about a five-minute break?"))

def routine_summary(only=None):
    data=state()
    lines=[]
    if not data["prefs"]["learning"]:lines.append("Routine learning is off.")
    for item in data["patterns"]:
        if only and only!=item["mode"]:continue
        mode=item["mode"].capitalize()
        if item["usual"]:
            lines.append(f"{mode} usually starts around {item['usual']}, based on {item['matches']} days.")
        elif item["days"]:
            lines.append(f"{mode} has no consistent time yet.")
    return " ".join(lines) or "No patterns yet. I look for similar start times on three different days."

def active_jobs(db):
    return {f'{r["id"]}:{r["due"]}':r for r in db.execute(
        "select id,kind,label,due from jobs where status='' and kind in ('timer','reminder')")}

def state(data=None,now=None):
    data=data or {}
    now=time.time() if now is None else now
    with schedule.store() as db:
        initialize(db)
        op=data.get("op")
        key=data.get("key")
        if op in ("pause","resume"):
            db.execute("insert or replace into alert_settings values('until',?)",
                       (int(now+3600) if op=="pause" else 0,))
        elif op=="set" and key in CATEGORIES and isinstance(data.get("enabled"),bool):
            db.execute("insert or replace into alert_settings values(?,?)",(key,int(data["enabled"])))
            if key in ("learning","breaks") and not data["enabled"]:
                db.execute("delete from heads_up where category=?",(key,))
        elif op=="forget" and key in MODES:
            db.execute("delete from routine_days where mode=?",(key,))
            db.execute("delete from heads_up where key=?",("habit:"+key,))
        elif op=="dismiss" and isinstance(key,str):
            db.execute("update heads_up set dismissed=1 where key=?",(key,))
        elif op=="clear":
            db.execute("update heads_up set dismissed=1 where dismissed=0")
        prefs=preferences(db)
        jobs=active_jobs(db)
        alerts=[]
        for item in db.execute("select * from heads_up where dismissed=0 and expires>? order by created desc,expires asc",(now,)):
            kind=item["category"]
            if not prefs[kind]: continue
            text=item["message"]
            if kind in ("timer","reminder"):
                job=jobs.get(item["key"])
                if job is None:continue
                minutes=max(1,math.ceil((job["due"]-now)/60))
                label="Your timer ends" if kind=="timer" else job["label"][:1].upper()+job["label"][1:]
                text=(f"{label} in {minutes} minutes." if minutes>1 else f"{label} in under a minute." if job["due"]-now<60 else f"{label} in one minute.")
            alerts.append(dict(key=item["key"],category=kind,title=NAMES[kind],text=text))
        return dict(patterns=profile(db,now),prefs=prefs,paused=prefs["until"]>now,alerts=alerts)

class Watcher:
    def __init__(self):
        self.since={}
        self.armed=set()
        self.previous=None

    def sample(self,now,cpu,memory,battery=None):
        fresh=[]
        if self.previous is None or not 0<now-self.previous<=25:
            self.since.clear()
        self.previous=now
        with schedule.store() as db:
            initialize(db)
            db.execute("delete from heads_up where expires<=?",(now,))
            prefs=preferences(db)
            jobs=active_jobs(db)
            self.armed.intersection_update(jobs)
            for key,job in jobs.items():
                if job["due"]-now>=120:self.armed.add(key)
            if prefs["until"]>now:
                self.since.clear()
                return []
            def add(key,cat,expires,text):
                if not prefs[cat]:return
                if db.execute("insert or ignore into heads_up values(?,?,?,?,?,0)",(key,cat,now,expires,text)).rowcount:
                    fresh.append(cat)
            clock=datetime.fromtimestamp(now)
            for item in profile(db,now):
                if not prefs["learning"] or not item["available"] or item["done"] or not item["usual"]:continue
                delta=distance(clock.hour*60+clock.minute,item["minute"])
                if -10<=delta<20:
                    mode=item["mode"]
                    add("habit:"+mode,"learning",now+(20-delta)*60-clock.second,
                        f"You usually start {mode} mode around {item['usual']}. Ready to start?")
            for key,job in jobs.items():
                left=job["due"]-now
                kind=job["kind"]
                if kind=="timer" and key not in self.armed:continue
                if 10<left<=(60 if kind=="timer" else 300):
                    add(key,kind,job["due"],"")
            for kind,value in (("cpu",cpu),("memory",memory)):
                if value is None or value<90 or not prefs[kind]:
                    self.since.pop(kind,None)
                    db.execute("update heads_up set dismissed=1 where key=? and dismissed=0",(kind,))
                    continue
                if now-self.since.setdefault(kind,now)>=60:
                    add(kind,kind,now+1800,f"{NAMES[kind]} usage has stayed at 90% or higher for a minute. Check System monitor.")
            if battery and not battery.power_plugged and 0<=battery.percent<=20:
                add("battery","battery",now+3600,"Battery is at 20% or less. Consider plugging in.")
            else:
                db.execute("delete from heads_up where key='battery'")
            return fresh if prefs["tray"] else []

def command(text):
    q=re.sub("[^a-z0-9 ]","",text.lower()).strip()
    q=re.sub(r"^(?:please |can you )","",q)
    specific=re.fullmatch(r"(?:when|what time) do i usually (study|do homework|work ?out|exercise)",q)
    if specific:
        return routine_summary("study" if specific[1] in ("study","do homework") else "workout")
    if q in ("what have you learned about me","what have you learned about my routines","what are my habits","what are my usual routines"):
        return routine_summary()
    if q in ("stop learning my routines","pause routine learning","turn off routine learning","turn on routine learning","resume routine learning"):
        enable=q.startswith(("turn on","resume"))
        state(dict(op="set",key="learning",enabled=enable))
        return "Routine learning is on." if enable else "Routine learning is off. You can clear saved times under Personalization."
    if re.fullmatch(r"(?:pause|snooze|mute) (?:my |the )?(?:proactive )?(?:alerts|heads ups|notifications)(?: for (?:an|one|1) hour)?",q):
        state({"op":"pause"})
        return "Proactive alerts paused for one hour. Timers and alarms will still ring."
    if re.fullmatch(r"(?:resume|unmute) (?:my |the )?(?:proactive )?(?:alerts|notifications)",q):
        state({"op":"resume"})
        return "Proactive alerts resumed."
    if re.fullmatch(r"(?:check|read|show|show me|what are|do i have|any)(?: my| any| new| proactive)* (?:alerts|notifications)",q):
        items=state()["alerts"]
        return " ".join(a["text"] for a in items[:3]) or "There are no active alerts."
    if q in ("whats coming up","what is coming up","whats next on my schedule","what do i have coming up"):
        now=time.time()
        with schedule.store() as db:
            rows=list(db.execute("select * from jobs where status='' and due>? order by due limit 3",(now,)))
        return "Next up. "+". ".join(schedule.describe(row) for row in rows) if rows else "Nothing is scheduled."
    return None

def run():
    import psutil,tray
    watch=Watcher()
    while True:
        try:
            with schedule.store() as db:
                initialize(db)
                prefs=preferences(db)
            cpu=psutil.cpu_percent() if prefs["cpu"] else None
            ram=psutil.virtual_memory().percent if prefs["memory"] else None
            battery=psutil.sensors_battery() if prefs["battery"] else None
            fresh=watch.sample(time.time(),cpu,ram,battery)
            if fresh and tray.active.is_set():tray.alert(fresh)
        except (OSError,sqlite3.Error,RuntimeError,psutil.Error):pass
        time.sleep(10)
