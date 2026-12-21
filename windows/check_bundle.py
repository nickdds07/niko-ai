from pathlib import Path
import subprocess,sys,os,time,io,wave
root=Path(__file__).resolve().parents[1]/'release/2.0.0/NIKO'
sys.path.insert(0,str(root))
import niko,numpy as np
assert niko.ai_root==root/"engine"
assert Path(np.__file__).is_relative_to(root)
clip=niko.speak("Hey Niko, are you there?")
with wave.open(io.BytesIO(clip)) as f:
    x=np.frombuffer(f.readframes(f.getnframes()),dtype="<i2")
    data=np.interp(np.arange(0,len(x),f.getframerate()/16000),np.arange(len(x)),x).astype("<f4")/32768
result=niko.transcribe(data.tobytes())
print("Packaged voice and transcription:",result,flush=True)
assert "hey" in result.lower()
niko.api="http://127.0.0.1:11468/api/"
env=dict(os.environ,OLLAMA_HOST="127.0.0.1:11468",OLLAMA_MODELS=str(root/"engine/models"),OLLAMA_NO_CLOUD="1")
with open(root.parents[2]/'.build/engine.log','w') as log:
    service=subprocess.Popen([root/"engine/Ollama/ollama.exe","serve"],env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(60):
            time.sleep(.4)
            if service.poll() is not None: raise RuntimeError('Ollama failed')
            try:
                print(niko.ollama("version"),flush=True)
                break
            except OSError: pass
        result=niko.ollama('chat',dict(model=niko.model,messages=[dict(role='user',content='What is two plus two? Respond in one word.')],stream=False,think=False,keep_alive=0,options=dict(num_ctx=3072,num_predict=20)))
        print("Packaged model:",result["message"]["content"])
        assert result["message"]["content"]
    finally:
        service.terminate()
        service.wait()
