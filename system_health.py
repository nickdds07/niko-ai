"""On-demand local Windows telemetry. Never collect command lines or window titles."""
import os
from pathlib import Path
import re
import subprocess
import threading
import time

_lock = threading.Lock()
_last = None
_stamp = 0

def graphics():
    exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/nvidia-smi.exe"
    try:
        line = subprocess.check_output([str(exe),
            "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
            "--format=csv,noheader,nounits"], text=True, timeout=2,
            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW).splitlines()[0]
        name, load, temp, used, total = map(str.strip, line.split(","))
        def number(value):
            return int(value) if value.isdecimal() else None
        return dict(name=name, gpu=number(load), temp=number(temp),
                    video=number(used), capacity=number(total))
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return dict(name="GPU sensor unavailable",gpu=None,temp=None,video=None,capacity=None)

def snapshot():
    import psutil
    global _last, _stamp
    with _lock:
        if _last and time.monotonic()-_stamp < .8:
            return _last
        count = psutil.cpu_count() or 1
        current = psutil.Process()
        current.cpu_percent()
        samples = []
        for proc in psutil.process_iter(["name","memory_info"]):
            if not proc.pid or not proc.info["name"] or not proc.info["memory_info"]:
                continue
            try:
                proc.cpu_percent()
                samples.append(proc)
            except psutil.Error:
                continue
        cpu = psutil.cpu_percent(interval=.35)
        worker = round(current.cpu_percent()/count,1)
        apps = {}
        for proc in samples:
            try:
                load = proc.cpu_percent()/count
                name = proc.info["name"].removesuffix(".exe")
                row = apps.setdefault(name,dict(name=name,cpu=0,ram=0))
                row["cpu"] += load
                row["ram"] += proc.info["memory_info"].rss
            except psutil.Error:
                continue
        for row in apps.values():
            row["ram"] = round(row["ram"]/2**20)
            row["cpu"] = min(100,round(row["cpu"],1))
        mem = psutil.virtual_memory()
        _last = dict(cpu=cpu,ram=mem.percent,used=round((mem.total-mem.available)/2**30,1),
                     total=round(mem.total/2**30,1),worker=worker,rss=round(current.memory_info().rss/2**20),
                     **graphics())
        for key in ("cpu","ram"):
            _last[key+"Apps"] = sorted(apps.values(),key=lambda a:a[key],reverse=True)[:4]
        _stamp = time.monotonic()
        return _last

def intent(text):
    q = re.sub("[^a-z0-9]+"," ",text.lower()).strip()
    q = re.sub(r"^(?:hey ni[ck]o )?(?:(?:can|could|would) you )?(?:please )?","",q)
    q = re.sub(r"\b([cg]) p u\b",r"\1pu",q).removesuffix(" please")
    q = re.sub(r"\br a m\b","ram",q)
    q = re.sub(r"\bsystem (?:monata|moniter|monita|monitors)$","system monitor",q)
    if re.fullmatch(r"(?:show(?: me)?|open|check|display|run)(?: my| the)? (?:system|computer|pc|performance|hardware)(?: performance| usage| health| diagnostics| monitor| dashboard| stats| breakdown)?",q):
        return "panel"
    if re.fullmatch(r"(?:why (?:is|s) (?:my |the )?(?:pc|p c|computer|laptop|system|desktop|machine|it)|(?:my )?(?:pc|computer|laptop|system) is) (?:running |so |running so |getting )?(?:slow|slowly|lagging|sluggish)(?: today| right now)?",q):
        return "slow"
    if re.search(r"^(?:what|which|who).*(?:using|taking|consuming|eating|uses).*most (?:ram|memory|cpu)",q):
        return "cpuApps" if "cpu" in q else "ramApps"
    if re.fullmatch(r"(?:show(?: me)?|open|run)(?: a| the)? (?:diagnostics|breakdown|task monitor)",q):
        return "panel"
    if re.fullmatch(r"how hot is (?:my |the )?(?:gpu|graphics card)",q):
        return "temp"
    if re.fullmatch(r"how hot is (?:my |the )?cpu|(?:what s |what is |check )?(?:my )?cpu temp(?:erature)?",q):
        return "noTemp"
    m = re.fullmatch(r"(?:(?:what s|what is|check|show me|tell me|how much|how high is) )?(?:(?:my|the|current) )*(gpu|graphics card|ram|memory|video memory|vram|cpu)(?: (usage|load|utilization|temperature|temp|am i using|is in use|is being used|is available))?(?: right now)?",q)
    if not m: return None
    if m[2] in ("temperature","temp"):
        return "temp" if m[1] in ("gpu","graphics card") else "noTemp"
    if m[2]=="is available" and m[1] not in ("ram","memory"): return None
    return {"graphics card":"gpu","ram":"ram","memory":"ram","vram":"video","video memory":"video"}.get(m[1],m[1])

def reply(kind,d):
    if kind=="noTemp": return "I can't read a CPU temperature sensor on this setup."
    if kind=="cpu": return f"CPU usage is {d['cpu']} percent."
    if kind=="ram": return f"Memory usage is {d['ram']} percent, with {round(d['total']-d['used'],1)} gigabytes available."
    if kind in ("temp","gpu","video"):
        if d[kind] is None: return "That graphics sensor is unavailable."
        if kind=="temp": return f"The GPU is at {d['temp']} degrees Celsius."
        if kind=="video": return f"Video memory in use is {d['video']} megabytes."
        return f"GPU usage is {d['gpu']} percent."
    if kind.endswith("Apps"):
        if not d[kind] or not d[kind][0][kind[:3]]: return "No clear leader in this sample."
        row=d[kind][0]
        name=re.sub(r"[^A-Za-z0-9 ._-]","",row["name"])[:42] or "One process"
        return (f"{name} leads this sample at {row['cpu']} percent CPU." if kind=="cpuApps"
                else f"{name} leads this sample with about {row['ram']} megabytes of working memory.")
    summary=f"CPU is at {d['cpu']} percent and memory is at {d['ram']} percent."
    if kind=="panel": return summary+" I'll show the live breakdown."
    if d["ram"]>=85: return summary+" Memory is under pressure. "+reply("ramApps",d)
    if d["cpu"]>=85: return summary+" CPU use is high. "+reply("cpuApps",d)
    if (d["gpu"] or 0)>=90: return summary+" GPU use is high in this sample."
    return summary+" I can't pinpoint the slowdown from this sample. Check the graphs while it happens."

def measure(kind):
    # A simple question should not enumerate every process or start GPU tools.
    import psutil
    if kind=="noTemp": return {}
    if kind=="cpu": return {"cpu":psutil.cpu_percent(interval=.25)}
    if kind=="ram":
        mem=psutil.virtual_memory()
        return dict(ram=mem.percent,used=round((mem.total-mem.available)/2**30,1),
                    total=round(mem.total/2**30,1))
    if kind in ("temp","video","gpu"): return graphics()
    return snapshot()
