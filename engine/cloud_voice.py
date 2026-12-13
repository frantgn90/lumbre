"""Optional Microsoft Edge speech. Only used when explicitly enabled in config.toml."""
import os,subprocess as sp,sys,tempfile
from pathlib import Path
if __name__=='__main__':
    import settings
    tool=os.path.expanduser(settings.load().get('executables',{}).get('edge_tts','edge-tts'))
    with tempfile.TemporaryDirectory(dir=os.environ.get('XDG_RUNTIME_DIR')) as tmp:
        source=Path(tmp)/'text.txt'
        output=Path(tmp)/'speech.mp3'
        source.write_text(sys.stdin.read()[:850])
        sp.run([tool,'-f',source,'-v','es-ES-ElviraNeural','--write-media',output],check=True,timeout=25)
        sp.run(['ffplay','-nodisp','-autoexit','-loglevel','error',output],check=True,timeout=90)
