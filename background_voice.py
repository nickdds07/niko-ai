"""Local, opt-in voice conversations for the NIKO tray process."""
from pathlib import Path
import json,re,threading,time,urllib.request,winsound
import windows_mic as mic

CONFIG=Path(__file__).with_name(".niko-wake.json")
STOP=re.compile(r"(?:(?:hey[ ,]+)?ni[ck]o[ ,]+shut[ -]*down|go to sleep|end conversation)[.!? ]*",re.I)
WAKE=re.compile(r"^hey[\s,!.?-]+ni[ck]o\b[\s,!.?-]*",re.I)

class Listener:
    def __init__(self,path=CONFIG):
        self.path=path
        self.lock=threading.Lock()
        self.pages={}
        self.version=0
        self.state="Off"
        self.style={}
        self.threshold=-35
        try:
            config=json.loads(path.read_text())
            self.enabled=config.get("enabled") is True
            db=config.get("threshold")
            if type(db) is int and -50<=db<=-20:self.threshold=db
        except (OSError,ValueError,AttributeError):
            self.enabled=False
        self.reset()

    def reset(self):
        self.until=0
        self.history=[]
        self.context={}

    def save_config(self,enabled,threshold):
        temp=self.path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(dict(enabled=enabled,threshold=threshold)))
        temp.replace(self.path)

    def set_threshold(self,db):
        if type(db) is not int or not -50<=db<=-20:raise ValueError("Invalid microphone threshold")
        with self.lock:
            self.save_config(self.enabled,db)
            self.threshold=db

    def enable(self,value):
        with self.lock:
            self.save_config(value,self.threshold)
            self.enabled=value
            self.version+=1
            self.state="Starting" if value else "Off"

    def visible(self):
        now=time.monotonic()
        self.pages={k:v for k,v in self.pages.items() if v>now}
        return bool(self.pages)

    def page(self,tab,visible,style):
        with self.lock:
            was=self.visible()
            if visible:
                self.pages[tab]=time.monotonic()+6
                self.style={k:style.get(k) for k in ("tone","length","rate")}
            else:
                self.pages.pop(tab,None)
            if bool(self.pages)!=was: self.version+=1

    def status(self):
        with self.lock:
            state="Off" if not self.enabled else "Paused while NIKO is visible" if self.visible() else self.state
            return dict(enabled=self.enabled,state=state)

    def allowed(self,version):
        with self.lock:
            return self.enabled and version==self.version and not self.visible() and mic.unlocked()

    def chat(self,question):
        body=dict(narrate=True,messages=self.history+[dict(role="user",content=question)],**self.context,**self.style)
        root="http://127.0.0.1:8765"
        req=urllib.request.Request(root+"/chat",json.dumps(body).encode(),{"Origin":root,"Content-Type":"application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=90) as response:
            text=response.read().decode()
            return json.loads(text) if response.headers.get_content_type()=="application/json" else dict(answer=text)

    def handle(self,text,allowed):
        text=text.strip()
        if self.until<=time.monotonic():
            self.reset()
            match=WAKE.match(text)
            if not match: return None
            text=text[match.end():]
        if STOP.fullmatch(text):
            self.reset()
            return None
        if not allowed(): return None
        if not text:
            return "I'm listening."
        if re.fullmatch(r"(?:turn off|disable) background (?:listening|voice|wake)[.!?]*",text,re.I):
            self.enable(False)
            return None
        if re.match(r"^(?:remember |save (?:this |a )?memory|show my memories)",text,re.I):
            return "Open NIKO in your browser to manage saved memories."
        if text.lower().rstrip(".?!") in ("clear memory","forget this conversation","start over"):
            self.reset()
            return "Conversation cleared."
        self.state="Thinking"
        reply=self.chat(text[:1000])
        if not allowed(): return None
        self.context={k:reply[k] for k in ("pendingItem","weatherDay","context") if reply.get(k)}
        if reply.get("topic"): self.context["newsTopic"]=reply["topic"]
        if reply.get("ticket"):
            return reply
        answer=reply["answer"]
        if not reply.get("scheduled") and not reply.get("weather"):
            self.history=(self.history+[dict(role="user",content=text[:1000]),dict(role="assistant",content=answer[:1200])])[-12:]
        return answer

    def run(self,transcribe,render,ready):
        while True:
            version=self.version
            allowed=lambda:ready.is_set() and self.allowed(version)
            if not allowed():
                self.reset()
                self.state="Paused" if self.enabled else "Off"
                time.sleep(.2)
                continue
            try:
                if time.monotonic()>=self.until: self.reset()
                self.state="In conversation" if self.until else "Listening for Hey Niko"
                pcm=mic.utterance(mic.frames,allowed,self.until,lambda:self.threshold)
                if pcm is None or not allowed(): continue
                self.state="Recognizing speech"
                text=transcribe(pcm)
                del pcm
                if not allowed() or not text: continue
                answer=self.handle(text,allowed)
                if not answer or not allowed(): continue
                self.state="Speaking"
                if isinstance(answer,dict):
                    import routines
                    step=answer
                    try:
                        while allowed():
                            for line in (step.get("result"),step.get("answer")):
                                if line and allowed():
                                    audio=render(line,self.style)
                                    if allowed(): winsound.PlaySound(audio,winsound.SND_MEMORY)
                            if not allowed() or not step.get("ticket"): break
                            step=routines.advance(step["ticket"])
                            if step.get("context"):self.context["context"]=step["context"]
                            if step.get("topic"):self.context["newsTopic"]=step["topic"]
                    finally:
                        if step.get("ticket"): routines.advance(step["ticket"],True)
                    self.until=time.monotonic()+20
                    continue
                audio=render(answer,self.style)
                if not allowed(): continue
                winsound.PlaySound(audio,winsound.SND_MEMORY)
                time.sleep(.25)
                self.until=time.monotonic()+20
            except Exception as exc:
                self.reset()
                self.state="Unavailable - retrying"
                print("Background voice:",type(exc).__name__,flush=True)
                time.sleep(3)

listener=Listener()
