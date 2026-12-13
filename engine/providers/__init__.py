"""One text/image request per turn. Only the local action validator runs desktop actions."""
import json,os,re,subprocess as sp
from pathlib import Path

def parse(text):
    text=re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}$','',text.strip())
    result=json.loads(text)
    if not isinstance(result,dict) or not isinstance(result.get('respuesta'),str) or not isinstance(result.get('acciones'),list) or not all(isinstance(a,str) for a in result['acciones']) or not all(type(result.get(k)) is bool for k in ('terminar','olvidar')):
        raise ValueError('Formato inválido')
    return result

def request(cfg,prompt,folder,schema,image=None):
    provider=cfg['provider']
    exe=os.path.expanduser(cfg.get('executables',{}).get(provider,provider))
    model=['--model',cfg['model']] if cfg['model'] else []
    env=dict(os.environ)
    env['PATH']=env.get('PATH','')+':'+str(Path.home()/'.local/share/mise/command-wrappers/bin')+':'+str(Path.home()/'.local/share/mise/shims')
    args=dict(cwd=folder,env=env,text=True,check=True,timeout=75,stderr=sp.DEVNULL)
    from . import codex,claude,gemini
    adapter={'codex':codex,'claude':claude,'gemini':gemini}[provider]
    if provider!='codex':
        prompt='Devuelve exclusivamente un objeto JSON sin markdown que cumpla este esquema: '+schema.read_text()+'\n'+prompt
    return parse(adapter.run(exe,model,prompt,folder,schema,image,cfg,args))
