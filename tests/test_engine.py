import os,runpy,tempfile,json,unittest,subprocess as sp
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).parent.resolve().parent
astra=runpy.run_path(str(ROOT/'engine/assistant.py'))
desktop=astra['desktop']
apps={'chrome':['google-chrome-stable']}
class Tests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base=Path(d.name)
        self.folder=self.base/'session'
        self.folder.mkdir()
        old=desktop.STORE
        desktop.STORE=self.base/'state/profile.json'
        self.addCleanup(setattr,desktop,'STORE',old)
    def cmd(self,action):return desktop.validate(action,apps,astra['command'])
    def apply(self,action):desktop.perform(action,self.cmd(action))
    def test_preferences(self):
        self.apply('guardar:estilo:breve')
        self.assertEqual(desktop.profile()['preferencias'],{'estilo':'breve'})
        self.assertEqual(desktop.STORE.stat().st_mode & 0o777,0o600)
        self.apply('olvidar:estilo')
        self.assertFalse(desktop.profile()['preferencias'])
    def test_tasks(self):
        self.apply('tarea:regar plantas')
        self.assertEqual(desktop.profile()['tareas']['1'],'regar plantas')
        self.apply('hecha:1')
        self.assertFalse(desktop.profile()['tareas'])
        self.assertEqual(self.cmd('aviso:10:regar plantas'),['omarchy','reminder','10','regar plantas'])
    def test_routine(self):
        self.apply('definir:trabajo:volumen:30|abrir:chrome')
        with patch('subprocess.Popen') as launch,patch('subprocess.run') as run:
            self.apply('rutina:trabajo')
            self.assertEqual(run.call_args.args[0][-1],'30%')
            launch.assert_called_once_with(apps['chrome'],start_new_session=True)
    def test_desktop(self):
        for a in ('brillo:60','silencio:si','mover:2','foco:izquierda','musica:pausa','pantalla:alternar','escritorio:4'):
            self.assertTrue(self.cmd(a))
        for a in ('brillo:0','volumen:101','abrir:desconocido','definir:x:rutina:x','aviso:0:test','ver','mover:11','definir:x:abrir:chrome|inventado'):
            with self.assertRaises((KeyError,ValueError)): self.cmd(a)
    def test_screen(self):
        def fake(cmd,**kw):
            if cmd[0]=='slurp': return sp.CompletedProcess(cmd,0,'10,10 100x100')
            if cmd[0]=='grim':
                Path(cmd[-1]).touch()
                return
            image='--image' in cmd
            if image: self.assertTrue(Path(cmd[cmd.index('--image')+1]).exists())
            result=dict(acciones=['abrir:chrome'] if image else ['ver'],respuesta='texto',olvidar=False,terminar=False)
            Path(cmd[-2]).write_text(json.dumps(result))
        active=self.base/'continuous';active.touch()
        with patch.dict(astra['execute'].__globals__,notify=lambda *a:None),patch('subprocess.run',fake),patch('time.sleep'),patch('subprocess.Popen') as launch:
            self.assertEqual(astra['execute']('Qué ves',self.folder,active),'texto')
            launch.assert_not_called()
            self.assertFalse((self.folder/'selection.png').exists())
    def test_wake(self):
        match=runpy.run_path(str(ROOT/'engine/wake.py'))['matches']
        self.assertTrue(match('oye astra'))
        self.assertFalse(match('oye hasta mañana'))
    def test_custom_phrase(self):
        import settings
        f=self.base/'config.toml'
        f.write_text('name="Pepito"\nprovider="gemini"\n')
        cfg=settings.load(f)
        match=runpy.run_path(str(ROOT/'engine/wake.py'))['matches']
        self.assertTrue(match('oye pepito',cfg))
        self.assertFalse(match('oye astra',cfg))
        f.write_text('provider="otro"')
        with self.assertRaises(ValueError): settings.load(f)
    def test_providers(self):
        import providers,settings
        expected=dict(acciones=['abrir:chrome'],respuesta='Hecho',terminar=False,olvidar=False)
        schema=self.folder/'format.json'
        schema.write_text('{}')
        image=self.folder/'selection.png'
        image.write_bytes(b'PNG')
        for provider in ['claude','gemini']:
            cfg=dict(settings.load(),provider=provider,model='test')
            output=json.dumps(expected)
            payload=dict(type='result',result=output) if provider=='claude' else dict(response=output)
            with patch('subprocess.run',return_value=sp.CompletedProcess([],0,json.dumps(payload))) as call:
                self.assertEqual(providers.request(cfg,'hola',self.folder,schema,image),expected)
                cmd=call.call_args.args[0]
                self.assertIn('test',cmd)
                if provider=='claude':
                    self.assertIn('--tools',cmd)
                    self.assertIn('base64',call.call_args.kwargs['input'])
                else:
                    self.assertIn('--policy',cmd)
                    self.assertIn('@selection.png',cmd[-1])
        with self.assertRaises(ValueError): providers.parse('{"acciones":["abrir:chrome"]}')
    def test_lock_resume(self):
        import settings
        wake=runpy.run_path(str(ROOT/'engine/wake.py'))
        mode=wake['mode']
        (self.base/'voxtype').mkdir()
        (self.base/'voxtype/state').write_text('idle')
        with patch.object(settings,'PAUSED',self.base/'paused'),patch.dict(mode.__globals__,BASE=self.base/'astra',unlocked=lambda:False):
            self.assertEqual(mode(),'locked')
            mode.__globals__['unlocked']=lambda:True
            self.assertEqual(mode(),'ready')
            settings.PAUSED.touch()
            self.assertEqual(mode(),'paused')
            settings.PAUSED.unlink()
            self.assertEqual(mode(),'ready')
if __name__=='__main__':unittest.main()
