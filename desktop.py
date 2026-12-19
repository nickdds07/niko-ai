"""Local desktop commands. Only fixed actions can reach Windows."""
import ctypes
import os
import re
import secrets
import subprocess
import time
import winreg
from pathlib import Path

actions = {
    "close_spotify": ("Close Spotify", r"(?:close|quit|exit|shut down) spotify"),
    "spotify": ("Open Spotify", r"(?:open|launch|start) spotify"),
    "code": ("Open Visual Studio Code", r"(?:open|launch|start) (?:visual studio code|vs ?code|v s code)"),
    "downloads": ("Open your Downloads folder", r"(?:open|show)(?: me)? (?:my |the )?downloads(?: folder)?"),
    "down": ("Lower system volume by one step", r"(?:(?:turn|bring) (?:the |my |system )?volume down|turn down (?:the |my )?volume|(?:lower|reduce|decrease) (?:the |my |system )?volume|volume down)"),
    "up": ("Raise system volume by one step", r"(?:turn (?:the |my |system )?volume up|turn up (?:the |my )?volume|(?:raise|increase) (?:the |my |system )?volume|volume up)"),
    "capture": ("Save the entire primary screen to Pictures / NIKO as a PNG", r"(?:take|save|capture) (?:a |the )?screen ?shot|capture (?:my |the )?screen"),
    "cpu": ("Read CPU usage", r"(?:what(?: s| is)? |show (?:me )?|check |tell me |get )?(?:the |my |your )?(?:current )?(?:cpu|c p u|processor) (?:usage|utilization|load)|how much cpu am i using"),
}


def identify(question):
    text = re.sub(r"[^a-z0-9]+", " ", question.lower()).strip()
    text = re.sub(r"^(?:hey )?ni[ck]o ", "", text)
    text = re.sub(r"^(?:(?:can|could|would) you )?(?:please )?", "", text)
    text = re.sub(r" please$", "", text)
    if re.fullmatch(r"(?:what s |what is |check |show |tell me )?(?:my |the )?(?:current )?(?:system )?volume(?: level)?",text):
        return "volume"
    if "volume" in text:
        text = re.sub(r" (?:by )?(?:one|1|a) step$", "", text)
    return next((key for key, (_, pattern) in actions.items() if re.fullmatch(pattern,text)), None)

def run_command(question):
    q = re.sub(r"\bc\.?\s*p\.?\s*u\b\.?", "cpu", question.lower().strip(" .?!"))
    if re.fullmatch(r"(?:(?:what(?:'s| is)|check|show me|tell me|how high is) )?(?:(?:my|the|current) )*cpu (?:usage|load|utilization)(?: right now)?", q):
        import psutil
        return f"Your computer is using {round(psutil.cpu_percent(interval=0.4))} percent of its CPU."
    key = identify(question)
    if not key:
        return None
    try:
        return execute(key)
    except (OSError, subprocess.SubprocessError):
        return "Windows couldn’t complete that action."

def close_spotify():
    # A normal window close lets Spotify honour its own tray preferences.
    script = """
    $apps = @(Get-Process -Name Spotify -ErrorAction SilentlyContinue |
        Where-Object { $_.SessionId -eq [System.Diagnostics.Process]::GetCurrentProcess().SessionId })
    if (!$apps.Count) { 'absent'; exit }
    $windows = @($apps | Where-Object { $_.MainWindowHandle -ne 0 })
    if (!$windows.Count) { 'background'; exit }
    foreach ($app in $windows) { [void]$app.CloseMainWindow() }
    for ($i=0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 100
        $visible = @($windows | Where-Object {
            $_.Refresh()
            !$_.HasExited -and $_.MainWindowHandle -ne 0
        })
        if (!$visible.Count) { 'closed'; exit }
    }
    'open'
    """
    shell = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([str(shell),"-NoProfile","-NonInteractive","-Command",script],
        capture_output=True, text=True, timeout=10, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return {
        "absent": "Spotify is already closed.",
        "background": "Spotify is running in the background with no open window.",
        "closed": "I closed the Spotify window.",
    }.get(result.stdout.strip(), "I couldn’t confirm that the Spotify window closed.")

def cpu_usage():
    def sample():
        idle, kernel, user = [ctypes.c_ulonglong() for _ in range(3)]
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            raise ctypes.WinError()
        return idle.value, kernel.value + user.value
    idle, total = sample()
    time.sleep(.35)
    idle2, total2 = sample()
    return round(100 * (1 - (idle2-idle)/max(1,total2-total)))

def known_folder(name, fallback):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as key:
        try:
            return Path(os.path.expandvars(winreg.QueryValueEx(key,name)[0]))
        except FileNotFoundError:
            return Path.home()/fallback

def volume_action(endpoint, key):
    before = round(endpoint.GetMasterVolumeLevelScalar()*100)
    if key == "volume":
        result = f"System volume is {before} percent."
    else:
        if key == "up":
            endpoint.VolumeStepUp(None)
        else:
            endpoint.VolumeStepDown(None)
        after = round(endpoint.GetMasterVolumeLevelScalar()*100)
        if before == after:
            result = f"Volume stayed at {after} percent."
        else:
            result = f"Volume changed from {before} to {after} percent."
    return result + (" Audio is muted." if endpoint.GetMute() else "")

def windows_volume(key):
    import comtypes
    from pycaw.pycaw import AudioUtilities
    comtypes.CoInitialize()
    try:
        return volume_action(AudioUtilities.GetSpeakers().EndpointVolume,key)
    except (OSError, AttributeError, comtypes.COMError):
        return "I couldn’t verify the Windows volume. Please check the volume slider."
    finally:
        comtypes.CoUninitialize()

def execute(key):
    if key == "close_spotify":
        return close_spotify()
    if key == "cpu":
        return f"CPU usage is {cpu_usage()} percent."
    if key in ("up","down","volume"):
        return windows_volume(key)
    if key == "capture":
        from PIL import ImageGrab
        folder = known_folder("My Pictures","Pictures")/"NIKO"
        folder.mkdir(parents=True,exist_ok=True)
        path = folder/(time.strftime("NIKO-%Y%m%d-%H%M%S-")+secrets.token_hex(3)+".png")
        ImageGrab.grab().save(path)
        return "Screenshot saved in the NIKO folder in Pictures."
    if key == "downloads":
        target = known_folder("{374DE290-123F-4565-9164-39C4925E467B}","Downloads")
        if not target.is_dir(): return "I couldn’t find Downloads."
    elif key == "spotify":
        target = r"shell:AppsFolder\SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify"
    elif key == "code":
        paths = [Path(os.environ["LOCALAPPDATA"])/"Programs",Path(os.environ["ProgramFiles"])]
        target = next((p/"Microsoft VS Code"/"Code.exe" for p in paths if (p/"Microsoft VS Code"/"Code.exe").is_file()),None)
        if not target: return "I couldn’t find Visual Studio Code on this computer."
    else:
        raise ValueError("Unknown action")
    os.startfile(str(target))
    return "Opening " + {"code":"Visual Studio Code","downloads":"Downloads","spotify":"Spotify"}[key] + "."
