#!/usr/bin/env python3
import fcntl, os, re, subprocess as sp, tempfile
from pathlib import Path

import json, time, html, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import desktop,settings,providers
CFG=settings.load()

def notify(msg, duration=3500, phase='info'):
    base = Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))/'astra'
    panel = settings.ROOT/'engine/panel.py'
    try:
        tmp=base/'panel.tmp'
        tmp.write_text(json.dumps([phase,msg,duration]))
        tmp.replace(base/'panel.json')
        proc=sp.Popen(['/usr/bin/python',panel],start_new_session=True,
                      env={**os.environ,'GDK_BACKEND':'wayland','LD_PRELOAD':'libgtk4-layer-shell.so.0'})
        if proc.wait(timeout=.32)==0: return
    except sp.TimeoutExpired:
        return
    except OSError:
        pass
    sp.run(['notify-send','-a',CFG['name'],'-t',str(min(duration,15000)),CFG['name'],'--',html.escape(msg)])

def applications():
    apps = {'chrome':['google-chrome-stable'],'navegador':['omarchy','launch','browser'],
            'terminal':['omarchy','launch','terminal'],'archivos':['flea','--gui']}
    for path in Path('/usr/share/applications').glob('*.desktop'):
        data = path.read_text(errors='replace').split('[Desktop Action')[0]
        if re.search(r'^(Hidden|NoDisplay)=true',data,re.M) or 'Type=Application' not in data:
            continue
        name = re.search(r'^Name=(.+)$',data,re.M)
        if name and re.fullmatch(r'[\w .+()-]{1,60}',name[1]):
            apps.setdefault(name[1].lower(),['gtk4-launch',path.name])
    return apps

def plan(text, history, apps, folder, image=None):
    fields = {'respuesta':{'type':'string'},'olvidar':{'type':'boolean'},
              'terminar':{'type':'boolean'},
              'acciones':{'type':'array','items':{'type':'string'}}}
    schema = folder/'format.json'
    schema.write_text(json.dumps(dict(type='object',properties=fields,required=list(fields),additionalProperties=False)))
    prompt = """Eres Astra, compañera de conversación por voz en Omarchy. Habla con naturalidad, en el idioma del usuario, con humor si encaja. Responde al último turno teniendo en cuenta el hilo, incluso alusiones, rectificaciones y errores del dictado. No exijas palabras clave. Da una respuesta útil y concreta que quepa en una notificación (hasta 450 caracteres, texto plano). Si hace falta aclarar algo, pregunta brevemente.
No uses herramientas directamente. Devuelve una respuesta y cero o más acciones que realizará el escritorio en orden. Solo si el usuario desea actuar ahora. En conversación, ejemplos, dudas, negaciones o peticiones ambiguas deja acciones vacío. No repitas acciones anteriores salvo que lo pida. No inventes resultados ni acceso a pantalla o archivos. Si algo no se puede hacer, explícalo. Si pide olvidar la conversación marca olvidar=true.
Marca terminar=true solo si el usuario se despide de ti o expresa que quiere dejar de conversar o que pares de escuchar ahora, incluso indirectamente («lo dejamos aquí», «me voy, hablamos mañana», «eso era todo, gracias»). Despídete brevemente y sin preguntas. Interpreta el turno actual en contexto. Usa terminar=false si solo agradece, cita una despedida, pregunta cómo decir adiós, niega querer acabar, cambia de tema o sigue pidiendo conversación. Ante la duda sigue conversando. Terminar no implica olvidar.
Acciones válidas: abrir:<nombre exacto del catálogo>, volumen:<entero de 0 a 100>, escritorio:<entero de 1 a 10>. Ejemplo: «abre Chrome, amigo» implica abrir:chrome. Usa el contexto para resolver «ahora al cuarenta» o «ábrelo». No añadas argumentos. Máximo cuatro acciones.
"""
    prompt += desktop.GUIDE
    payload = dict(imagen_adjunta=image is not None,contexto=desktop.context(),catalogo=sorted(apps),historial=history,turno_actual=text)
    prompt=prompt.replace('Eres Astra,','Eres '+CFG['name']+',')+'\n'+'Idioma de respuesta preferido: '+CFG['language']+'\n'+CFG['instructions']+'\n'
    return providers.request(CFG,prompt+json.dumps(payload,ensure_ascii=False),folder,schema,image)

def command(action, apps):
    kind, _, value = action.partition(':')
    if kind == 'abrir' and value in apps:
        return apps[value]
    if kind == 'volumen' and re.fullmatch(r'100|[1-9]?[0-9]',value):
        return ['wpctl','set-volume','@DEFAULT_AUDIO_SINK@',value+'%']
    if kind == 'escritorio' and re.fullmatch(r'10|[1-9]',value):
        return ['hyprctl','dispatch','workspace',value]
    return desktop.control(action)

def execute(text, folder, active=None):
    global CFG
    CFG=settings.load()
    if not text: return notify('No he oído nada.')
    memory = folder.parent/'conversation.json'
    history = []
    if memory.exists():
        if time.time()-memory.stat().st_mtime < CFG['history_minutes']*60:
            try: history = json.loads(memory.read_text())
            except ValueError: pass
        else: memory.unlink()
    notify('Pensando…',80000,'wait')
    apps = applications()
    try:
        result = plan(text,history,apps,folder)
        if result['acciones']==['ver']:
            try:
                image=desktop.select_image(folder,notify,active)
            except (OSError,sp.SubprocessError):
                return notify('No pude capturar esa zona de la pantalla.',6000)
            if active is not None and not active.exists(): return None
            if image is None:
                if active is not None: return 'Selección cancelada.'
                return notify('Selección cancelada.')
            notify('Leyendo la selección…',80000,'wait')
            try:
                analysis=plan(text,history,apps,folder,image)
            finally:
                image.unlink(missing_ok=True)
            result=dict(respuesta=analysis['respuesta'],acciones=[],terminar=False,olvidar=False)
        reply = result['respuesta'].strip()
        actions = result['acciones']
        if not isinstance(actions,list) or len(actions)>4: raise ValueError()
        commands = [desktop.validate(a,apps,command) for a in actions]
    except (OSError,sp.SubprocessError):
        return notify(CFG['provider']+' no respondió. Comprueba la conexión y la sesión del proveedor.',9000)
    except (ValueError,KeyError,AttributeError,TypeError):
        return notify('No pude interpretar la respuesta. No ejecuté ninguna acción.')
    if active is not None and not active.exists():
        return (active.parent/'panel.json').unlink(missing_ok=True)
    done = []
    for action,cmd in zip(actions,commands):
        try:
            desktop.perform(action,cmd)
            done.append(action)
        except (OSError,sp.SubprocessError,KeyError,ValueError):
            reply = 'No pude completar '+action+'.'
            break
    if result.get('olvidar') or any(a.startswith(('olvidar:','borrar:')) for a in done):
        memory.unlink(missing_ok=True)
    else:
        history.append(dict(usuario=text,astra=reply,acciones=done))
        tmp = folder/'history'
        tmp.write_text(json.dumps(history[-CFG['history_turns']:],ensure_ascii=False))
        tmp.replace(memory)
    if active is not None and result.get('terminar') is True:
        (active.parent/'panel.json').unlink(missing_ok=True)
        return None
    if active is not None: return reply or 'Listo.'
    notify(reply or 'Listo.',min(35000,max(6000,len(reply)*70)),'reply')

def main():
    root = Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))
    base = root/'astra'
    base.mkdir(mode=0o700,exist_ok=True)
    import sys
    chat = '--chat' in sys.argv
    if chat and (base/'continuous').exists():
        (base/'continuous').unlink(missing_ok=True)
        return (base/'panel.json').unlink(missing_ok=True)
    lock = (base/'lock').open('w')
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: return
    state = (root/'voxtype/state').read_text().strip()
    if chat:
        import runpy
        module=runpy.run_path(str(settings.ROOT/'engine/continuous.py'))
        return module['run'](base,root/'voxtype/state',notify,execute)
    flag = base/'active'
    transcript = base/'voice.txt'
    if state == 'idle':
        flag.unlink(missing_ok=True)
        transcript.unlink(missing_ok=True)
        (base/'panel.json').unlink(missing_ok=True)
        time.sleep(.09)
        sp.run(['voxtype','record','start','--file='+str(transcript),'--no-auto-submit'],check=True)
        # Only Lumbre's one-shot shortcut owns this marker, never ordinary dictation.
        flag.write_text(str(int(time.time())))
        notify('Pulsa '+CFG['shortcut']+' para terminar.',61000,'listen')
    elif state == 'recording' and flag.exists():
        notify('Transcribiendo…',126000,'wait')
        try:
            result = sp.run(['voxtype','record','stop','--wait','--wait-file',str(transcript)],timeout=125)
            if result.returncode == 3: return notify('No he oído nada.')
            result.check_returncode()
            text = transcript.read_text().strip()
        finally:
            flag.unlink(missing_ok=True)
            transcript.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as folder:
            execute(text,Path(folder))
    else: notify('Voxtype está ocupado. Termina el dictado e inténtalo de nuevo.')

if __name__ == '__main__':
    try: main()
    except (OSError,sp.SubprocessError) as error:
        notify('No se pudo completar la orden. '+str(error)[:160],7000)
