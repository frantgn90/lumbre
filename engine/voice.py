import signal
import ctypes as c, sys, wave, subprocess as sp, tempfile, os
from pathlib import Path
home=Path.home()
import settings,shutil
data=settings.DATA
voice='es_ES-sharvard-medium'
model=data/(voice+'.onnx')
python=data/'env/bin/python'

def install():
    uv=shutil.which('uv') or home/'.local/share/mise/installs/uv/latest/.mise-bins/uv'
    sp.run([uv,'venv','--python','3.12',data/'env','--allow-existing'],check=True)
    sp.run([uv,'pip','install','--python',python,'piper-tts>=1.3,<2'],check=True)
    with tempfile.TemporaryDirectory(dir=data) as tmp:
        sp.run([python,'-m','piper.download_voices',voice],cwd=tmp,check=True)
        for name in [voice+'.onnx.json',voice+'.onnx']:
            (Path(tmp)/name).replace(data/name)

def synthesize(text,path):
    if model.exists() and python.exists():
        try:
            sp.run([python,'-m','piper','-m',model,'-s','1','-f',path],input=text,text=True,check=True,timeout=30)
            return
        except (OSError,sp.SubprocessError): pass
    if shutil.which('espeak-ng'):
        sp.run(['espeak-ng','-v','es+f3','-w',path,'--stdin'],text=True,input=text,check=True)
        return
    root=Path(settings.load().get('espeak',{}).get('root','/usr')).expanduser()
    lib=c.CDLL(str(root/'lib/x86_64-linux-gnu/libespeak-ng.so.1'))
    rate=lib.espeak_Initialize(2,0,os.fsencode(root/'share'),0)
    if rate<=0 or lib.espeak_SetVoiceByName(b'es+f3'): raise RuntimeError()
    lib.espeak_SetParameter(1,159,0)
    with wave.open(str(path),'wb') as wav:
        wav.setparams((1,2,rate,0,'NONE',''))
        @c.CFUNCTYPE(c.c_int,c.c_void_p,c.c_int,c.c_void_p)
        def audio(ptr,n,events):
            if ptr and n: wav.writeframesraw(c.string_at(ptr,n*2))
            return 0
        lib.espeak_SetSynthCallback(audio)
        buf=text.encode()
        if lib.espeak_Synth(buf,len(buf)+1,0,1,0,1,None,None): raise RuntimeError()

if __name__=='__main__':
    if 'install' in sys.argv: install()
    else:
        def cancel(*args): raise SystemExit
        signal.signal(signal.SIGTERM,cancel)
        with tempfile.TemporaryDirectory(dir=os.environ.get('XDG_RUNTIME_DIR')) as tmp:
            path=Path(tmp)/'reply.wav'
            synthesize(sys.stdin.read(),path)
            sp.run(['pw-play',path],check=True)
