"""Short RAM-only PCM buffers from the Windows default recording device."""
import ctypes as c
import time
from collections import deque

class Format(c.Structure):
    _pack_=1
    _fields_=[("tag",c.c_ushort),("channels",c.c_ushort),("rate",c.c_uint),
              ("bps",c.c_uint),("align",c.c_ushort),("bits",c.c_ushort),("extra",c.c_ushort)]

class Header(c.Structure):
    _fields_=[("data",c.c_void_p),("size",c.c_uint),("used",c.c_uint),
              ("user",c.c_size_t),("flags",c.c_uint),("loops",c.c_uint),
              ("next",c.c_void_p),("reserved",c.c_size_t)]

mm=c.WinDLL("winmm")
user=c.WinDLL("user32")
user.OpenInputDesktop.restype=c.c_void_p
user.CloseDesktop.argtypes=[c.c_void_p]

def unlocked():
    desktop=user.OpenInputDesktop(0,False,0x100)
    if not desktop: return False
    user.CloseDesktop(desktop)
    return True

def check(result):
    if result: raise OSError("Microphone error "+str(result))

def frames(allowed):
    handle=c.c_void_p()
    fmt=Format(1,1,16000,32000,2,16,0)
    check(mm.waveInOpen(c.byref(handle),-1,c.byref(fmt),0,0,0))
    queue=deque()
    try:
        for _ in range(12):
            data=c.create_string_buffer(1280)
            header=Header(c.addressof(data),1280)
            check(mm.waveInPrepareHeader(handle,c.byref(header),c.sizeof(header)))
            queue.append((header,data))
            check(mm.waveInAddBuffer(handle,c.byref(header),c.sizeof(header)))
        check(mm.waveInStart(handle))
        last=time.monotonic()
        while allowed():
            header,data=queue[0]
            if not header.flags&1:
                if time.monotonic()-last>2: raise OSError("Microphone stalled")
                time.sleep(.01)
                continue
            if not header.used: raise OSError("Microphone disconnected")
            last=time.monotonic()
            block=data.raw[:header.used]
            check(mm.waveInAddBuffer(handle,c.byref(header),c.sizeof(header)))
            queue.rotate(-1)
            yield block
    finally:
        mm.waveInReset(handle)
        for header,data in queue:
            mm.waveInUnprepareHeader(handle,c.byref(header),c.sizeof(header))
        mm.waveInClose(handle)

def utterance(blocks,allowed,deadline,threshold=lambda:-35):
    """Keep 400 ms of pre-roll, wait for speech, then 640 ms of silence."""
    import numpy as np
    chunks=deque()
    voiced=quiet=0
    for block in blocks(allowed):
        if deadline and time.monotonic()>deadline: return
        x=np.frombuffer(block,dtype="<i2").astype("<f4")/32768
        chunks.append(x)
        if np.mean(x*x)>=10**(threshold()/10):
            voiced+=1
            quiet=0
        else:
            quiet+=1
        if voiced<3:
            if quiet>=5: voiced=0
            while len(chunks)>10: chunks.popleft()
        elif quiet>=16 or len(chunks)>=375:
            return np.concatenate(chunks).tobytes()
