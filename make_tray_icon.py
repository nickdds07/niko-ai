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
            # A monoline N drawn inside the circle, with the ICO origin at the lower left.
            edge=min(math.hypot(abs(a)-.30,max(0,abs(b)-.31)),
                     math.hypot(a-.30*max(-1,min(1,(a*.30-b*.31)/.1861)),
                                b+.31*max(-1,min(1,(a*.30-b*.31)/.1861))))
            ink=max(0,min(1,(.083-edge)*n/2+.5))
            rgba=(6+ring*(34+150*shine),22+glow*70+ring*162,51+glow*140+ring*110,255*alpha)
            rgba=tuple(v*(1-ink)+w*ink for v,w in zip(rgba,(207,247,255,255)))
            red,green,blue,opacity=[min(255,round(v)) for v in rgba]
            pixels.extend((blue,green,red,opacity))
    mask=bytes(((n+31)//32)*4*n)
    dib=struct.pack("<IiiHHIIiiII",40,n,n*2,1,32,0,len(pixels),0,0,0,0)+pixels+mask
    header+=struct.pack("<BBBBHHII",n,n,0,0,1,32,len(dib),6+16*len(sizes)+len(images))
    images+=dib
Path(__file__).with_name("assets").joinpath("niko.ico").write_bytes(header+images)
