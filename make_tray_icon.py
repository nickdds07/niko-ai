"""Build a multi-resolution Windows icon from a circular blue light profile."""
import math,struct
from pathlib import Path

sizes=(16,20,24,32,40,48,64)
header=struct.pack("<HHH",0,1,len(sizes))
images=b""
for n in sizes:
    pixels=bytearray()
    for y in range(n):
        for x in range(n):
            a,b=(2*x+1)/n-1,(2*y+1)/n-1
            r=math.hypot(a,b)
            alpha=min(1,max(0,(1-r)*n/2))
            ring=math.exp(-((r-.72)/.135)**2)
            glow=math.exp(-((r-.7)/.35)**2)
            shine=max(0,(a+b)*.97)**4
            rgba=(6+ring*(34+150*shine),22+glow*70+ring*162,51+glow*140+ring*110,255*alpha)
            red,green,blue,opacity=[min(255,round(v)) for v in rgba]
            pixels.extend((blue,green,red,opacity))
    mask=bytes(((n+31)//32)*4*n)
    dib=struct.pack("<IiiHHIIiiII",40,n,n*2,1,32,0,len(pixels),0,0,0,0)+pixels+mask
    header+=struct.pack("<BBBBHHII",n,n,0,0,1,32,len(dib),6+16*len(sizes)+len(images))
    images+=dib
Path(__file__).with_name("assets").joinpath("niko.ico").write_bytes(header+images)
