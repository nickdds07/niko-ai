import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
import webbrowser

root = Path(__file__).resolve().parent
url = "http://127.0.0.1:8765/"
log = root / "startup-errors.log"

def ready():
    try:
        with urllib.request.urlopen(url, timeout=2) as page:
            return b"orb.js" in page.read()
    except OSError:
        return False

if not ready():
    print("Starting NIKO and checking Ollama...", flush=True)
    with log.open("ab") as errors:
        process = subprocess.Popen([sys.executable, "-E", "-s", "-B", "niko.py"], cwd=root,
            stdin=subprocess.DEVNULL, stdout=errors, stderr=errors,
            creationflags=subprocess.CREATE_NO_WINDOW)
    deadline = time.monotonic() + 75
    while not ready():
        if process.poll() is not None or time.monotonic() >= deadline:
            sys.exit(f"NIKO could not start. See {log}")
        time.sleep(.5)

print("NIKO is ready at", url)
if "--no-browser" not in sys.argv:
    webbrowser.open(url)
