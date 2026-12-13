#!/usr/bin/python
import os,sys,time,subprocess as sp
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import settings
base=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))/'astra'
op=sys.argv[1] if len(sys.argv)>1 else 'status'
if op=='status':
    path=base/'wake.status'
    print(path.read_text().split()[0] if path.exists() and time.time()-path.stat().st_mtime<6 else 'offline')
elif op in ('name','provider','phrase','model'):
    import re,json,tempfile
    if len(sys.argv)!=3: raise SystemExit('Indica un único valor entre comillas.')
    key='wake_phrase' if op=='phrase' else op
    path=settings.CONFIG
    text=path.read_text()
    line=key+' = '+json.dumps(sys.argv[2],ensure_ascii=False)
    text,count=re.subn('^'+key+r'\s*=.*$',lambda m:line,text,count=1,flags=re.M)
    if not count: text=line+'\n'+text
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as handle:
        handle.write(text)
    tmp=Path(handle.name)
    try:
        try: cfg=settings.load(tmp)
        except (TypeError,ValueError) as err: raise SystemExit('Configuración no válida: '+str(err))
        tmp.replace(path)
        print(cfg['phrase'],cfg['provider'])
    finally: tmp.unlink(missing_ok=True)
elif op=='check':
    cfg=settings.load()
    print(cfg['phrase'],cfg['provider'])
elif op in ('toggle','pause','resume','start'):
    settings.STATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    if op=='toggle': op='resume' if settings.PAUSED.exists() else 'pause'
    if op=='pause':
        settings.PAUSED.touch()
        if (base/'continuous').exists():
            (base/'continuous').unlink(missing_ok=True)
            (base/'panel.json').unlink(missing_ok=True)
    elif op=='resume': settings.PAUSED.unlink(missing_ok=True)
    if op=='start': sp.run(['systemctl','--user','daemon-reload'],check=True)
    sp.run(['systemctl','--user','start','astra-wake.service'],check=True)
else: raise SystemExit('astra-control status | check | pause | resume | toggle | start | name | phrase | provider | model')
