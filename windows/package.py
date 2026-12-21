"""Stage a private Windows runtime. Only the explicit application files are copied."""
from pathlib import Path
import shutil,sys,json,zipfile,hashlib
root=Path(__file__).resolve().parent.parent
out=root/'release'/'2.0.0'/'NIKO'
ai=root/'engine'
runtime=Path(sys.executable).parent
def cp(src,dst):
    if src.is_dir():
        for child in src.iterdir():
            if child.name in ('__pycache__','Scripts','graph-tools','.git','bin','site-packages','test','tests','model.onnx'): continue
            cp(child,dst/child.name)
    else:
        dst.parent.mkdir(parents=True,exist_ok=True)
        if not dst.exists() or dst.stat().st_mtime_ns!=src.stat().st_mtime_ns or dst.stat().st_size!=src.stat().st_size:
            shutil.copy2(src,dst)

def stage():
    for name in 'niko.py agentic.py context_engine.py proactive.py nasa-reference.json vision_search.py screen_view.py screen.js sessions.js routines.py system_health.py schedule_local.py tray.py background_voice.py windows_mic.py conversation.py desktop.py knowledge.py websearch.py live_weather.py launch.py facts.json index.html orb.js studio.js schedule.js memory.js settings.js mic-buffer.js assets/niko.ico'.split():
        cp(root/name,out/name)
    for f in ['Lib','DLLs','LICENSE.txt','python.exe','pythonw.exe','python3.dll','python312.dll','vcruntime140.dll','vcruntime140_1.dll']:
        cp(runtime/f,out/'runtime'/f)
    packages=runtime/'Lib/site-packages'
    for p in packages.iterdir():
        if p.name in ('PIL','numpy','numpy.libs') or p.name.startswith(('numpy-','pillow-')):
            cp(p,out/'runtime/Lib/site-packages'/p.name)
    cp(root/'.voice-tools',out/'.voice-tools')
    for p in (ai/'speech-libs').iterdir():
        if p.name not in ('numpy','numpy.libs','onnxruntime','__pycache__','bin') and not p.name.startswith(('numpy-','onnxruntime-')):
            cp(p,out/'engine/speech-libs'/p.name)
    cp(ai/'whisper-base.en',out/'engine/whisper-base.en')
    cp(ai/'Ollama/ollama.exe',out/'engine/Ollama/ollama.exe')
    for p in (ai/'Ollama/lib/ollama').iterdir():
        if p.is_file(): cp(p,out/'engine/Ollama/lib/ollama'/p.name)
    for tag in ("qwen3/1.7b","qwen3-vl/2b-instruct"):
        manifest=Path("models/manifests/registry.ollama.ai/library")/tag
        info=json.loads((ai/manifest).read_text())
        cp(ai/manifest,out/'engine'/manifest)
        for layer in [info['config'],*info['layers']]:
            name=layer['digest'].replace(':','-')
            cp(ai/'models/blobs'/name,out/'engine/models/blobs'/name)
    sdk=root/'.build/webview'
    for f in ['Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll']:
        cp(sdk/'lib/net462'/f,out/f)
    cp(sdk/'runtimes/win-x64/native/WebView2Loader.dll',out/'WebView2Loader.dll')
    for f in ('LICENSE.txt','NOTICE.txt'):
        cp(sdk/f,out/'licenses/WebView2'/f)
    print('Staged',out)

def archive():
    target=out.parent/'NIKO-2.0.0-win-x64.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for f in out.rglob('*'):
            if not f.is_file() or '__pycache__' in f.parts: continue
            if f.name=='direct_url.json' or f.name.startswith('.niko-') or f.name.endswith(('.log','.sqlite','.pyc')): continue
            z.write(f,f.relative_to(out),compress_type=zipfile.ZIP_STORED if f.stat().st_size>64000000 else zipfile.ZIP_DEFLATED)
    with target.open('rb') as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    target.with_suffix('.sha256').write_text(digest+'  '+target.name+'\n')
    print(target.stat().st_size,digest)
if __name__=='__main__':
    if '--zip' in sys.argv: archive()
    else: stage()
