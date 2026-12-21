"""Measure local request routing without model downloads, real apps or real timers."""
import json,sys,time,statistics,tempfile
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import agentic,proactive,routines,schedule_local

def exam():
    step=agentic.start("Help me prepare for my biology exam without a timer")
    while step.get("ticket"):step=routines.advance(step["ticket"])
    assert "Practice" in str(step["goal"])

def intent():
    assert routines.mode_request("Let's work out")=="workout"

def measure(fn):
    for i in range(5):fn()
    samples=[]
    for i in range(100):
        start=time.perf_counter_ns()
        fn()
        samples.append((time.perf_counter_ns()-start)/1e6)
    return {"median_ms":round(statistics.median(samples),4),"p95_ms":round(sorted(samples)[94],4)}

with tempfile.TemporaryDirectory() as folder,patch.object(schedule_local,"DB",Path(folder)/"benchmark.sqlite"):
    routines.saved()
    print(json.dumps({f.__name__:measure(f) for f in (intent,exam,proactive.state)},indent=2))
