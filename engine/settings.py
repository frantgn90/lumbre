import os,re,tomllib
from pathlib import Path
CONFIG=Path(os.environ.get('XDG_CONFIG_HOME',Path.home()/'.config'))/'lumbre/config.toml'
STATE=Path(os.environ.get('XDG_STATE_HOME',Path.home()/'.local/state'))/'astra'
PAUSED=STATE/'paused'
DATA=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'lumbre'
ROOT=Path(__file__).resolve().parent.parent
MODELS={'es':'vosk-model-small-es-0.42','en':'vosk-model-small-en-us-0.15'}
def shortcut(value):
    keys=[part.strip().upper() for part in value.split('+')]
    if len(keys)<2 or not re.fullmatch(r'[A-Z0-9]|F(?:[1-9]|1[0-2])',keys[-1]) or not set(keys[:-1])<={'CTRL','ALT','SHIFT','SUPER'} or len(keys)!=len(set(keys)):
        raise ValueError('Shortcut · Ctrl + Alt + A')
    return ' + '.join(sorted(keys[:-1], key=['SUPER','CTRL','ALT','SHIFT'].index)+keys[-1:])
def normalize(s):
    return ' '.join(re.findall(r'[^\W\d_]+',s.casefold()))
def load(path=None):
    if path is None: path=CONFIG
    d=tomllib.loads(path.read_text()) if path.exists() else {}
    defaults=dict(language='es',shortcut='CTRL + ALT + A',chat_shortcut='CTRL + ALT + C',name='Astra',wake_phrase='Oye, {name}',aliases=[],provider='codex',model='',voice='off',
                  silence_seconds=1.4,idle_seconds=45,history_turns=12,history_minutes=30,instructions='')
    for key,v in defaults.items():
        d.setdefault(key,v)
        if not isinstance(d[key],(int,float) if key=='silence_seconds' else type(v)): raise ValueError(key)
    if d['language'] not in MODELS: raise ValueError('language')
    for key in ('shortcut','chat_shortcut'): d[key]=shortcut(d[key])
    if d['shortcut']==d['chat_shortcut']: raise ValueError('Duplicate shortcut')
    if not re.fullmatch(r'[^\W\d_][\w -]{0,29}',d['name']): raise ValueError('name')
    if d['provider'] not in ('codex','gemini','claude'): raise ValueError('provider')
    if d['voice'] not in ('off','local','edge'): raise ValueError('voice')
    for key,lo,hi in [('idle_seconds',5,50),('silence_seconds',.4,5),('history_turns',1,50),('history_minutes',1,1440)]:
        if not lo<=d[key]<=hi: raise ValueError(key)
    d['phrase']=d['wake_phrase'].replace('{name}',d['name'])
    d['phrases']=[normalize(s) for s in [d['phrase'],*d['aliases']]]
    if any(not 2<=len(s.split())<=6 for s in d['phrases']): raise ValueError('wake_phrase')
    return d
