#!/usr/bin/python
"""Opt-in local voice activation, foreground or systemd."""
import os,sys,json,subprocess as sp,tempfile,zipfile,select,time,re,fcntl
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import settings
DATA=settings.DATA
ENV=DATA/'wake-env'
PYTHON=ENV/'bin/python'
MODEL=DATA/settings.MODELS[sys.argv[-1] if '--install' in sys.argv else settings.load()['language']]
BASE=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))/'astra'


os.environ['PATH']=os.environ.get('PATH','')+':/usr/share/omarchy/bin:'+str(Path.home()/'.local/bin')
STATUS=BASE/'wake.status'
def publish(state):
    tmp=BASE/'wake.tmp'
    tmp.write_text(state+' '+str(int(time.time())))
    tmp.replace(STATUS)

def setup():
    import shutil
    uv=shutil.which('uv') or Path.home()/'.local/share/mise/installs/uv/latest/.mise-bins/uv'
    if Path(uv).exists():
        if not PYTHON.exists(): sp.run([uv,'venv','--python','3.12',ENV],check=True)
        sp.run([uv,'pip','install','--python',PYTHON,'vosk==0.3.45'],check=True)
    else:
        if not PYTHON.exists(): sp.run([sys.executable,'-m','venv',ENV],check=True)
        sp.run([PYTHON,'-m','pip','install','vosk==0.3.45'],check=True)
    if not MODEL.exists():
        with tempfile.TemporaryDirectory(dir=DATA) as d:
            archive=Path(d)/'voice.zip'
            sp.run(['curl','-fL','--max-time','240','--proto','=https','-o',archive,'https://alphacephei.com/vosk/models/'+MODEL.name+'.zip'],check=True)
            with zipfile.ZipFile(archive) as z: z.extractall(d)
            (Path(d)/MODEL.name).rename(MODEL)

def unlocked():
    return sp.run(['omarchy-hyprland-session-locked'],timeout=3).returncode==1

def recognizer(model,cfg=None):
    import vosk
    cfg=cfg or settings.load()
    phrases=[p for p in cfg['phrases'] if all(model.vosk_model_find_word(w)>=0 for w in p.split())]
    if not phrases: raise ValueError('Frase fuera del vocabulario de Vosk. Configura aliases.')
    return vosk.KaldiRecognizer(model,16000,json.dumps(phrases+(['hello '+phrases[0].split()[-1],'morning tomorrow something else','[unk]'] if cfg['language']=='en' else ['hola '+phrases[0].split()[-1],'mañana luego ahora hola otra cosa','[unk]']),ensure_ascii=False))

def matches(text,cfg=None):
    phrases=(cfg or settings.load())['phrases']
    text=text.strip().lower().removeprefix('[unk] ')
    return text in phrases or ('oye astra' in phrases and text=='oye asta')

def revision():
    try: return settings.CONFIG.stat().st_mtime_ns
    except FileNotFoundError: return 0

def mode():
    if '--service' in sys.argv:
        if not (settings.ROOT/'manifest.json').exists(): raise SystemExit(0)
        try:
            layout=json.loads((Path.home()/'.config/omarchy/shell.json').read_text())['bar']['layout']
            if not any(w.get('id')=='lumbre.assistant' for group in layout.values() if isinstance(group,list) for w in group if isinstance(w,dict)):
                end_chat()
                raise SystemExit(0)
        except (OSError,ValueError,KeyError): return 'waiting'
    if settings.PAUSED.exists(): return 'paused'
    if not unlocked(): return 'locked'
    if (BASE/'continuous').exists(): return 'chat'
    try: state=(BASE.parent/'voxtype/state').read_text().strip()
    except OSError: return 'waiting'
    return 'ready' if state=='idle' else 'busy'

def wait_for_call(model,cfg,version):
    rec=recognizer(model,cfg)
    print('Esperando «'+cfg['phrase']+'»…',flush=True)
    mic=sp.Popen(['pw-record','--raw','--rate=16000','--channels=1','--format=s16','-'],stdout=sp.PIPE,bufsize=0)
    try:
        deadline=0
        while True:
            if settings.PAUSED.exists() or revision()!=version or (BASE/'continuous').exists(): return False
            if time.monotonic()>deadline:
                if mode()!='ready': return False
                publish('listening')
                deadline=time.monotonic()+1
            if not select.select([mic.stdout],[],[],.2)[0]: continue
            block=os.read(mic.stdout.fileno(),4000)
            if not block: raise OSError('Sin micrófono.')
            if rec.AcceptWaveform(block):
                text=json.loads(rec.Result())['text']
                if '--debug' in sys.argv: print('Detector:',text or '—',flush=True)
                if matches(text,cfg): return mode()=='ready'
    finally:
        mic.terminate()
        try: mic.wait(timeout=2)
        except sp.TimeoutExpired:
            mic.kill()
            mic.wait()
        mic.stdout.close()

def end_chat():
    (BASE/'continuous').unlink(missing_ok=True)
    (BASE/'panel.json').unlink(missing_ok=True)

def main():
    if '--help' in sys.argv:
        print('astra-wake [--debug] | astra-control toggle | astra-control status')
        return
    if '--install' in sys.argv:
        DATA.mkdir(parents=True,exist_ok=True)
        setup()
        (ENV/'ready').touch()
        return
    if sys.prefix!=str(ENV):
        if not (ENV/'ready').exists() or not MODEL.exists() or not PYTHON.exists():
            if '--service' in sys.argv: raise SystemExit('Ejecuta astra-wake para instalar Vosk.')
            setup()
            (ENV/'ready').touch()
        os.execv(PYTHON,[str(PYTHON),str(Path(__file__).resolve()),*sys.argv[1:]])
    import vosk
    BASE.mkdir(mode=0o700,exist_ok=True)
    lock=(BASE/'wake.lock').open('w')
    while True:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if '--service' not in sys.argv: raise SystemExit('El detector ya está activo.')
            publish('legacy')
            time.sleep(2)
    vosk.SetLogLevel(-1)
    model=vosk.Model(str(MODEL))
    while True:
        try:
            state=mode()
            if state!='ready':
                if state=='locked' and (BASE/'continuous').exists(): end_chat()
                publish(state)
                time.sleep(.8)
                continue
            version=revision()
            cfg=settings.load()
            if not wait_for_call(model,cfg,version) or mode()!='ready': continue
            publish('chat')
            chat=sp.Popen([settings.ROOT/'lumbre','chat'])
            try:
                while chat.poll() is None:
                    if settings.PAUSED.exists() or not unlocked():
                        end_chat()
                        break
                    publish('chat')
                    time.sleep(.6)
            finally:
                if chat.poll() is None: end_chat()
        except (ValueError,TypeError,OSError,sp.SubprocessError) as err:
            publish('error')
            print(err,file=sys.stderr,flush=True)
            time.sleep(3)

if __name__=='__main__':
    try: main()
    except KeyboardInterrupt: print('Detector detenido.')
