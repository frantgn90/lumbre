import ctypes as c, os, time, select, subprocess as sp, tempfile, re
from collections import deque
import settings
CFG=settings.load()

class Speech:
    def __init__(self):
        self.lib=c.CDLL('libwebrtc-audio-processing-1.so.3')
        self.lib.WebRtcVad_Create.restype=c.c_void_p
        self.v=c.c_void_p(self.lib.WebRtcVad_Create())
        if not self.v or self.lib.WebRtcVad_Init(self.v) or self.lib.WebRtcVad_set_mode(self.v,2):
            raise OSError('Detector de voz no disponible')
        self.window=deque(maxlen=15)
        self.started=False
        self.quiet=0

    def feed(self,frame):
        if len(frame)!=640: raise OSError('Audio incompleto')
        voice=self.lib.WebRtcVad_Process(self.v,16000,frame,320)
        if voice<0: raise OSError('Audio inválido')
        self.window.append(voice)
        self.started |= sum(self.window)>=9
        self.quiet=0 if voice else self.quiet+1
        return self.started and self.quiet>=round(CFG['silence_seconds']*50)

    def __del__(self):
        if getattr(self,'v',None): self.lib.WebRtcVad_Free(self.v)

def capture(active):
    detector=Speech()
    mic=sp.Popen(['pw-record','--raw','--rate=16000','--channels=1','--format=s16','-'],stdout=sp.PIPE,bufsize=0)
    try:
        start=time.monotonic()
        buf=b''
        while active.exists():
            elapsed=time.monotonic()-start
            if elapsed>54 or (elapsed>CFG['idle_seconds'] and not detector.started): return False
            if not select.select([mic.stdout],[],[],.15)[0]: continue
            chunk=os.read(mic.stdout.fileno(),640-len(buf))
            if not chunk: raise OSError('No hay señal de PipeWire')
            buf+=chunk
            if len(buf)<640: continue
            if elapsed>.4 and detector.feed(buf): return True
            buf=b''
        return False
    finally:
        mic.terminate()
        try: mic.wait(timeout=1)
        except sp.TimeoutExpired:
            mic.kill()
            mic.wait()
        mic.stdout.close()

def run(base,state,notify,execute):
    active=base/'continuous'
    transcript=base/'continuous.txt'
    active.touch()
    answer='Habla y haz una pausa. '+CFG['chat_shortcut']+' para salir.'
    recording=False
    try:
        while active.exists():
            if state.read_text().strip()!='idle':
                return notify('Voxtype está ocupado.')
            transcript.unlink(missing_ok=True)
            notify(answer,62000,'chat')
            if not active.exists(): break
            sp.run(['voxtype','record','start','--file='+str(transcript),'--no-auto-submit','--no-osd'],check=True)
            recording=True
            if not capture(active) or not active.exists(): break
            notify('Transcribiendo…',126000,'wait')
            result=sp.run(['voxtype','record','stop','--wait','--wait-file',str(transcript)],timeout=125)
            if result.returncode==3: break
            result.check_returncode()
            recording=False
            if not active.exists(): break
            text=transcript.read_text().strip()
            transcript.unlink()
            if not text or re.fullmatch(r'(?:'+re.escape(CFG['name'])+r'[, ]+)?(?:deja de escuchar|fin de la conversación|termina la conversación)[.!?]*',text,re.I): break
            with tempfile.TemporaryDirectory(dir=base) as folder:
                from pathlib import Path
                answer=execute(text,Path(folder),active)
            if not answer: return
        (base/'panel.json').unlink(missing_ok=True)
    finally:
        active.unlink(missing_ok=True)
        if recording and state.read_text().strip()=='recording':
            sp.run(['voxtype','record','cancel'])
        transcript.unlink(missing_ok=True)
