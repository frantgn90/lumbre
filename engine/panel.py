import os,json,time,math,fcntl,tomllib,subprocess as sp,signal
from pathlib import Path
import gi
gi.require_version('Gtk4LayerShell','1.0')
gi.require_version('Gtk','4.0')
from gi.repository import Gtk4LayerShell as Layer, Gtk, GLib, Gdk
data=Path(__file__).parent
base=Path(os.environ['XDG_RUNTIME_DIR'])/'astra'
event=base/'panel.json'
lock=(base/'panel.lock').open('w')
try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError: raise SystemExit
# None disables speech. Providers read the reply from stdin and play it.
import settings
CFG=settings.load()
VOICE_PROVIDER = CFG['voice']
# 'edge' sends reply text to Microsoft. Keep None for text only.
VOICE_COMMANDS = {'local': ['/usr/bin/python', data/'voice.py'],
                  'edge': ['/usr/bin/python', data/'cloud_voice.py']}
mute=settings.DATA/'muted'
try: colors=tomllib.loads((Path.home()/'.local/state/omarchy/current/theme/colors.toml').read_text())
except (ValueError,OSError): colors={}
bg=colors.get('background','#151E26')
fg=colors.get('foreground','#ECE5D8')
accent=colors.get('accent','#F3B77B')
css=Gtk.CssProvider()
css.load_from_data(f"""
window {{ background:transparent; }}
#card {{background:{bg};color:{fg};border:1px solid alpha({accent},.62);border-radius:22px;padding:16px 21px;}}
#brand {{font-size:17px;font-weight:700;color:{accent};}}
#body {{font-size:16px;margin-top:8px;}}
#bar {{background:{accent};border-radius:3px;}}
button {{background:transparent;color:{fg};border:0;box-shadow:none;padding:3px 7px;min-height:22px;font-size:13px;}}
button:hover {{background:alpha({accent},.16);}}
""".encode())
Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),css,800)
win=Gtk.Window()
Layer.init_for_window(win)
Layer.set_namespace(win,'astra')
Layer.set_layer(win,Layer.Layer.OVERLAY)
Layer.set_anchor(win,Layer.Edge.BOTTOM,True)
Layer.set_margin(win,Layer.Edge.BOTTOM,65)
Layer.set_keyboard_mode(win,Layer.KeyboardMode.NONE)
card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
card.set_name('card')
win.set_child(card)
row=Gtk.Box(spacing=8)
card.append(row)
title=Gtk.Label(label='✦  '+CFG['name'])
title.set_name('brand')
row.append(title)
bars=[]
wave=Gtk.Box(spacing=3)
wave.set_size_request(87,30)
row.append(wave)
for i in range(13):
    bar=Gtk.Box(valign=Gtk.Align.CENTER)
    bar.set_name('bar')
    wave.append(bar)
    bars.append(bar)
status=Gtk.Label(hexpand=True,xalign=0)
row.append(status)
body=Gtk.Label(wrap=True,xalign=0,max_width_chars=54,selectable=True)
body.set_name('body')
body.set_size_request(440,-1)
card.append(body)
loop=GLib.MainLoop()
player=None
stamp=0
deadline=0
def stop():
    global player
    if player and player.poll() is None:
        try: os.killpg(player.pid,signal.SIGTERM)
        except ProcessLookupError: pass
        player.wait()
    player=None

def speak():
    global player
    if VOICE_PROVIDER not in VOICE_COMMANDS: return
    player=sp.Popen(VOICE_COMMANDS[VOICE_PROVIDER],stdin=sp.PIPE,text=True,start_new_session=True)
    player.stdin.write(body.get_text())
    player.stdin.close()
    status.set_text('Hablando')

def toggle(btn):
    if mute.exists():
        mute.unlink()
        if phase=='reply': speak()
    else:
        mute.touch()
        stop()
        if phase=='reply': status.set_text('Respuesta')
    btn.set_label('Activar voz' if mute.exists() else 'Silenciar')

def download(btn):
    btn.set_sensitive(False)
    btn.set_label('Descargando…')
    proc=sp.Popen(['/usr/bin/python',data/'voice.py','install'],start_new_session=True)
    def check():
        if proc.poll() is None: return True
        btn.set_visible(proc.returncode!=0)
        btn.set_label('Reintentar')
        btn.set_sensitive(True)
        return False
    GLib.timeout_add(500,check)

def close(*args):
    if args and phase=='chat':
        (base/'continuous').unlink(missing_ok=True)
    stop()
    win.destroy()
    try:
        if event.stat().st_mtime_ns==stamp: event.unlink()
    except FileNotFoundError: pass
    loop.quit()

def button(label,fn):
    btn=Gtk.Button(label=label)
    btn.connect('clicked',fn)
    row.append(btn)
    return btn
if VOICE_PROVIDER == 'local':
    install=button('Voz HD',download)
    install.set_tooltip_text('Descargar Piper y una voz española para uso local')
    install.set_visible(not (settings.DATA/'es_ES-sharvard-medium.onnx').exists())
if VOICE_PROVIDER in VOICE_COMMANDS:
    button('Activar voz' if mute.exists() else 'Silenciar',toggle)
dismiss=button('✕',close)
def update():
    global stamp,deadline,phase,player
    now=time.monotonic()
    try: version=event.stat().st_mtime_ns
    except FileNotFoundError:
        close()
        return False
    if stamp!=version:
        stamp=version
        stop()
        phase,text,duration=json.loads(event.read_text())
        deadline=now+duration/1000
        body.set_text(text[:850])
        status.set_text(dict(chat='Escuchando · '+CFG['chat_shortcut'],listen='Escuchando',wait='Procesando',reply='Respuesta',info='Aviso')[phase])
        dismiss.set_visible(phase in ('reply','info','chat'))
        win.present()
        if phase=='reply' and VOICE_PROVIDER in VOICE_COMMANDS and not mute.exists(): speak()
    if player and player.poll() is not None:
        status.set_text('Respuesta' if player.returncode==0 else 'Sin audio')
        player=None
        deadline=max(deadline,now+2)
    if now>deadline and not player:
        close()
        return False
    for i,b in enumerate(bars):
        h=4 if not player and phase in ('reply','info') else 5+int((11-abs(i-6))*(1+math.sin(now*(6 if phase=='wait' else 12)+i*.86)))
        b.set_size_request(4,h)
    return True
if update():
    GLib.timeout_add(60,update)
    loop.run()
