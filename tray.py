"""Native Windows notification area and per-user sign-in settings."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import os
import subprocess
import sys
import threading
import webbrowser
import winreg
from background_voice import listener

ROOT = Path(__file__).resolve().parent
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "NikoAI"
URL = "http://127.0.0.1:8765/"
WINDOW = "NikoAI.Tray.0.9.3"
CALLBACK = 0x8001
active = threading.Event()

def open_window():
    exe=ROOT/"NIKO.exe"
    if exe.is_file():
        subprocess.Popen([str(exe)],cwd=ROOT)
    else:
        webbrowser.open(URL)

def startup_command():
    if (ROOT/"NIKO.exe").is_file():
        return subprocess.list2cmdline([str(ROOT/"NIKO.exe"),"--background"])
    exe = Path(sys.executable).with_name("pythonw.exe")
    if not exe.is_file():
        raise FileNotFoundError(exe)
    return subprocess.list2cmdline([str(exe), "-B", str(ROOT/"launch.py"), "--no-browser"])

def startup_value():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            return winreg.QueryValueEx(key, NAME)[0]
    except FileNotFoundError:
        return None

def startup_enabled():
    return startup_value() == startup_command()

def configure(enabled):
    target = startup_command()
    current = startup_value()
    if current is not None and current != target:
        raise OSError("A different NikoAI startup entry exists. It was left unchanged.")
    if bool(current) != enabled:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, target)
            else:
                winreg.DeleteValue(key, NAME)
    if startup_enabled() != enabled:
        raise OSError("Windows did not save the sign-in setting.")

user = c.WinDLL("user32",use_last_error=True)
shell = c.WinDLL("shell32",use_last_error=True)
kernel = c.WinDLL("kernel32",use_last_error=True)
ptr = c.c_void_p
word = c.c_size_t
signed = c.c_ssize_t
Proc = c.WINFUNCTYPE(signed,ptr,w.UINT,word,signed)

class WindowClass(c.Structure):
    _fields_=[("style",w.UINT),("proc",Proc),("extra",c.c_int),("windowExtra",c.c_int),
              ("instance",ptr),("icon",ptr),("cursor",ptr),("background",ptr),
              ("menu",w.LPCWSTR),("name",w.LPCWSTR)]

class Icon(c.Structure):
    _fields_=[("size",w.DWORD),("hwnd",ptr),("uid",w.UINT),("flags",w.UINT),
              ("callback",w.UINT),("icon",ptr),("tip",w.WCHAR*128),
              ("state",w.DWORD),("mask",w.DWORD),("info",w.WCHAR*256),
              ("timeout",w.UINT),("title",w.WCHAR*64),("infoFlags",w.DWORD),
              ("guid",c.c_byte*16),("balloon",ptr)]

def api(fn, result, *args):
    fn.restype=result
    fn.argtypes=args
    return fn

notify=api(shell.Shell_NotifyIconW,w.BOOL,w.DWORD,c.POINTER(Icon))
default=api(user.DefWindowProcW,signed,ptr,w.UINT,word,signed)
create=api(user.CreateWindowExW,ptr,w.DWORD,w.LPCWSTR,w.LPCWSTR,w.DWORD,
           c.c_int,c.c_int,c.c_int,c.c_int,ptr,ptr,ptr,ptr)
load=api(user.LoadImageW,ptr,ptr,w.LPCWSTR,w.UINT,c.c_int,c.c_int,w.UINT)
instance=api(kernel.GetModuleHandleW,ptr,w.LPCWSTR)(None)
register=api(user.RegisterClassW,w.ATOM,c.POINTER(WindowClass))
append=api(user.AppendMenuW,w.BOOL,ptr,w.UINT,word,w.LPCWSTR)
popup=api(user.CreatePopupMenu,ptr)
track=api(user.TrackPopupMenu,w.UINT,ptr,w.UINT,c.c_int,c.c_int,c.c_int,ptr,ptr)
post=api(user.PostMessageW,w.BOOL,ptr,w.UINT,word,signed)
destroy=api(user.DestroyWindow,w.BOOL,ptr)
foreground=api(user.SetForegroundWindow,w.BOOL,ptr)
destroy_menu=api(user.DestroyMenu,w.BOOL,ptr)
destroy_icon=api(user.DestroyIcon,w.BOOL,ptr)
message=api(user.MessageBoxW,c.c_int,ptr,w.LPCWSTR,w.LPCWSTR,w.UINT)

def alert(categories):
    # Keep reminder names off Windows notifications.
    with listener.lock:
        if listener.visible():return
    hwnd=api(user.FindWindowW,ptr,w.LPCWSTR,w.LPCWSTR)(WINDOW,None)
    if not hwnd:return
    notice=Icon()
    notice.size=c.sizeof(Icon)
    notice.uid=1
    notice.hwnd=hwnd
    notice.flags=0x10
    notice.title="NIKO"
    labels={"learning":"A routine suggestion is ready.","reminder":"A reminder is coming up.","timer":"Your timer is almost done.",
            "cpu":"CPU usage has stayed high.","memory":"Memory usage has stayed high.",
            "battery":"Your battery is low."}
    notice.info=(labels[categories[0]] if len(categories)==1 else "Several alerts are ready.")+" Open NIKO for details."
    notice.infoFlags=0x11
    notify(1,c.byref(notice))

def show_menu(hwnd):
    menu=popup()
    try:
        append(menu,0,1,"Open NIKO")
        try:
            flags=8 if startup_enabled() else 0
        except OSError:
            flags=3
        append(menu,flags,2,"Start at sign-in")
        status=listener.status()
        append(menu,8 if status["enabled"] else 0,4,"Background voice")
        append(menu,3,5,status["state"])
        append(menu,0x800,0,None)
        append(menu,0,3,"Exit NIKO")
        point=w.POINT()
        user.GetCursorPos(c.byref(point))
        foreground(hwnd)
        choice=track(menu,0x102,point.x,point.y,0,hwnd,None)
        post(hwnd,0,0,0)
    finally:
        destroy_menu(menu)
    if choice==1:
        open_window()
    elif choice==2:
        try:
            configure(not startup_enabled())
        except OSError as exc:
            message(hwnd,str(exc),"NIKO startup",0x30)
    elif choice==4:
        try: listener.enable(not listener.enabled)
        except OSError: message(hwnd,"Could not save the microphone setting.","NIKO",0x30)
    elif choice==3:
        post(hwnd,0x10,0,0)

def run(stop):
    # A hidden top-level window receives TaskbarCreated after Explorer restarts.
    recreated=user.RegisterWindowMessageW("TaskbarCreated")
    data=Icon()
    data.size=c.sizeof(Icon)
    data.uid=1
    data.flags=7
    data.callback=CALLBACK
    data.tip="NIKO is running. Right-click for options."
    data.icon=load(None,str(ROOT/"assets"/"niko.ico"),1,0,0,0x10|0x40)
    if not data.icon:
        raise c.WinError(c.get_last_error())

    def install():
        if notify(0,c.byref(data)) or notify(1,c.byref(data)):
            active.set()
            user.KillTimer(ptr(data.hwnd),1)
        else:
            active.clear()
            user.SetTimer(ptr(data.hwnd),1,3000,None)

    @Proc
    def window(hwnd,msg,wp,lp):
        if msg==CALLBACK:
            if lp in (0x202,0x405):
                open_window()
            elif lp==0x205:
                show_menu(hwnd)
            return 0
        if msg==recreated or msg==0x113:
            install()
            return 0
        if msg==0x10:
            destroy(hwnd)
            return 0
        if msg==2:
            notify(2,c.byref(data))
            active.clear()
            user.PostQuitMessage(0)
            return 0
        return default(hwnd,msg,wp,lp)

    cls=WindowClass(proc=window,instance=instance,name=WINDOW)
    if not register(c.byref(cls)):
        raise c.WinError(c.get_last_error())
    data.hwnd=create(0,WINDOW,"NIKO",0,0,0,0,0,None,None,instance,None)
    if not data.hwnd:
        raise c.WinError(c.get_last_error())
    install()
    msg=w.MSG()
    try:
        while user.GetMessageW(c.byref(msg),None,0,0)>0:
            user.TranslateMessage(c.byref(msg))
            user.DispatchMessageW(c.byref(msg))
    finally:
        destroy_icon(data.icon)
        stop()

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["enable","disable","status"])
    action=parser.parse_args().action
    if action!="status":
        configure(action=="enable")
    print("Start at sign-in:",startup_enabled())
