"""Install per-user integration only after the user saves the welcome form."""
import fcntl, json, os, re, shutil, subprocess as sp, sys, tempfile, tomllib
from pathlib import Path
import settings as s

HOME=Path.home()
CONFIG=HOME/'.config'
BINDINGS=CONFIG/'hypr/bindings.lua'
UNIT=CONFIG/'systemd/user/astra-wake.service'
CLI=HOME/'.local/bin/lumbre'
STAMP=s.STATE/'plugin-version'
DISABLED=s.STATE/'uninstalled'
RUNTIME=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))/'astra'
START='-- BEGIN lumbre.assistant'
END='-- END lumbre.assistant'
UNIT_TEXT="""# Managed by lumbre.assistant
[Unit]
Description=Lumbre local wake phrase detector
PartOf=graphical-session.target
After=voxtype.service
Wants=voxtype.service
ConditionPathExists=%h/.config/omarchy/plugins/lumbre.assistant/lumbre

[Service]
Type=simple
ExecStart=%h/.config/omarchy/plugins/lumbre.assistant/lumbre wake --service
Restart=on-failure
RestartSec=8
UMask=0077
Environment=PYTHONUNBUFFERED=1
"""
KEYS=('name','wake_phrase','language','provider','model','shortcut','chat_shortcut')

def write(path,text,mode=0o600):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as handle:
        handle.write(text)
    tmp=Path(handle.name)
    tmp.chmod(mode)
    tmp.replace(path)

def configuration(values):
    text=(s.CONFIG if s.CONFIG.exists() else s.ROOT/'defaults.toml').read_text()
    top,sep,tables=text.partition('\n[')
    for k in KEYS:
        v=values[k].strip()
        if len(v)>100 or not v.isprintable() and v: raise ValueError(k)
        if k.endswith('shortcut'): v=s.shortcut(v)
        line=k+' = '+json.dumps(v,ensure_ascii=False)
        top,n=re.subn('^'+k+r'\s*=.*$',lambda _:line,top,count=1,flags=re.M)
        if not n: top+=('\n'+line)
    text=top+sep+tables
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'check.toml'
        path.write_text(text)
        return text,s.load(path)

def bindings(old,cfg):
    if old.count(START)!=old.count(END) or old.count(START)>1:
        raise ValueError('Invalid Lumbre block in bindings.lua')
    other=re.sub(re.escape(START)+'.*?'+re.escape(END)+'\n?', '',old,flags=re.S)
    if cfg is None: return other
    lines=[START]
    for key,label,arg in [('shortcut','Lumbre','ask'),('chat_shortcut','Lumbre chat','chat')]:
        hotkey=s.shortcut(cfg[key])
        for raw in re.findall(r'(?m)^\s*(?:hl|o)\.(?:bind|rebind|bind_hold)\(\s*["\x27]([^"\x27]+)',other):
            try: occupied=s.shortcut(raw)
            except ValueError: continue
            if hotkey==occupied: raise ValueError('Shortcut already assigned · '+hotkey)
        lines.append(f'o.bind("{hotkey}", "{label}", os.getenv("HOME") .. "/.local/bin/lumbre {arg}")')
    return other.rstrip('\n')+'\n'+'\n'.join(lines+[END,''])

def service(*args):
    sp.run(['systemctl','--user',*args],check=True,timeout=25)

def activate():
    version=json.loads((s.ROOT/'manifest.json').read_text())['version']+' '+s.load()['language']
    reload_needed=not STAMP.exists() or STAMP.read_text()!=version
    if reload_needed: service('daemon-reload')
    service('restart' if reload_needed else 'start',UNIT.name)
    if reload_needed: write(STAMP,version)

def prepare(cfg):
    model=s.DATA/s.MODELS[cfg['language']]
    if not (model/'am/final.mdl').exists() or not (s.DATA/'wake-env/bin/python').exists():
        sp.run([s.ROOT/'lumbre','wake','--install',cfg['language']],check=True,timeout=540,stdout=sys.stderr)
    script="""import vosk,sys,json
vosk.SetLogLevel(-1)
model=vosk.Model(sys.argv[1])
sys.exit(0 if any(all(model.vosk_model_find_word(w)>=0 for w in p.split()) for p in json.loads(sys.argv[2])) else 3)"""
    result=sp.run([s.DATA/'wake-env/bin/python','-c',script,model,json.dumps(cfg['phrases'])],timeout=30)
    if result.returncode==3: raise ValueError('Vosk · Frase desconocida / Unknown wake phrase')
    result.check_returncode()

def apply(values):
    text,cfg=configuration(values)
    if not shutil.which('voxtype'): raise ValueError('Omarchy → Setup → Dictation → Voxtype')
    executable=cfg.get('executables',{}).get(cfg['provider'],cfg['provider'])
    if not shutil.which(os.path.expanduser(executable)): raise ValueError('CLI · '+executable)
    if not BINDINGS.exists(): raise ValueError('Omarchy · bindings.lua')
    if CLI.exists() and CLI.resolve()!=s.ROOT/'lumbre': raise ValueError(str(CLI)+' already exists')
    if UNIT.exists() and not UNIT.read_text().startswith('# Managed by lumbre.assistant'): raise ValueError(str(UNIT)+' already exists')
    before=BINDINGS.read_text()
    after=bindings(before,cfg)
    prepare(cfg)
    if BINDINGS.read_text()!=before: raise ValueError('bindings.lua changed. Retry.')
    if shutil.which('luac'): sp.run(['luac','-p','-'],input=after,text=True,check=True)
    old={p:p.read_text() if p.exists() else None for p in (BINDINGS,s.CONFIG,UNIT,STAMP,DISABLED)}
    had_cli=CLI.exists()
    try:
        if not had_cli:
            CLI.parent.mkdir(parents=True,exist_ok=True)
            CLI.symlink_to(s.ROOT/'lumbre')
        if before!=after:
            write(s.STATE/'bindings.before.lua',before)
            write(BINDINGS,after,BINDINGS.stat().st_mode & 0o777)
        write(s.CONFIG,text)
        if old[UNIT]!=UNIT_TEXT: write(UNIT,UNIT_TEXT)
        DISABLED.unlink(missing_ok=True)
        activate()
    except Exception:
        for path,prior in old.items():
            if prior is None: path.unlink(missing_ok=True)
            elif not path.exists() or path.read_text()!=prior: write(path,prior)
        if not had_cli: CLI.unlink(missing_ok=True)
        raise

def uninstall():
    write(DISABLED,'1')
    if UNIT.exists() and UNIT.read_text().startswith('# Managed by lumbre.assistant'):
        service('stop',UNIT.name)
        UNIT.unlink()
        service('daemon-reload')
    if BINDINGS.exists() and START in BINDINGS.read_text():
        write(BINDINGS,bindings(BINDINGS.read_text(),None),BINDINGS.stat().st_mode & 0o777)
    if CLI.is_symlink() and CLI.resolve()==s.ROOT/'lumbre': CLI.unlink()
    STAMP.unlink(missing_ok=True)

def info():
    cfg=s.load()
    try: theme=tomllib.loads((HOME/'.local/state/omarchy/current/theme/colors.toml').read_text())
    except (OSError,ValueError): theme={}
    colors={k:v for k,v in theme.items() if isinstance(v,str) and re.fullmatch('#[a-fA-F0-9]{6}',v)}
    return dict(values={k:cfg[k] for k in KEYS},colors=colors,first=not UNIT.exists() or not s.CONFIG.exists(),
                installed=[p for p in ('codex','claude','gemini') if shutil.which(p)],voxtype=bool(shutil.which('voxtype')))

def main(op):
    if op=='info': print(json.dumps(info())); return
    RUNTIME.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=(RUNTIME/'install.lock').open('w')
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        if op=='bootstrap': return
        raise ValueError('Lumbre · Busy')
    if op=='save':
        apply(json.loads(sys.stdin.readline()))
        print(json.dumps({'ok':True}))
    elif op=='uninstall': uninstall()
    elif op=='bootstrap':
        if DISABLED.exists(): return
        if not s.CONFIG.exists() or not UNIT.exists():
            sp.Popen([s.ROOT/'lumbre','welcome'],start_new_session=True)
        else: activate()

if __name__=='__main__':
    try: main(sys.argv[1])
    except (OSError,ValueError,TypeError,KeyError,sp.SubprocessError) as err:
        print(json.dumps({'error':str(err)[:300]}))
        sys.exit(1)
