import os,sys,shutil,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))
import integration as ins
import settings as s

class Install(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        home=Path(d.name)
        for module,paths in [(ins,dict(BINDINGS='bindings.lua',UNIT='unit',CLI='bin/lumbre',STAMP='state/version',DISABLED='state/off')),
                             (s,dict(CONFIG='cfg/config.toml',STATE='state',DATA='data'))]:
            for key,rel in paths.items():
                swap=patch.object(module,key,home/rel)
                swap.start()
                self.addCleanup(swap.stop)
        ins.BINDINGS.write_text('-- existing binding\n')
        self.original=ins.BINDINGS.read_text()
        self.cfg=s.load()
        for func in ['prepare','service']:
            swap=patch.object(ins,func)
            setattr(self,func,swap.start())
            self.addCleanup(swap.stop)
        self.cfg['provider']='codex'
        lookup=shutil.which
        swap=patch('shutil.which',lambda name: '/usr/bin/true' if name in ('codex','voxtype') else lookup(name))
        swap.start()
        self.addCleanup(swap.stop)
    def test_roundtrip(self):
        ins.apply(self.cfg)
        self.assertTrue(ins.CLI.is_symlink())
        self.assertEqual(ins.UNIT.read_text(),ins.UNIT_TEXT)
        self.cfg.update(name='Pepito',shortcut='Ctrl + Alt + P')
        ins.apply(self.cfg)
        self.assertEqual(s.load()['phrase'],'Oye, Pepito')
        self.assertEqual(ins.BINDINGS.read_text().count(ins.START),1)
        self.assertIn('CTRL + ALT + P',ins.BINDINGS.read_text())
        ins.uninstall()
        self.assertEqual(ins.BINDINGS.read_text(),self.original)
        self.assertTrue(s.CONFIG.exists())
        self.assertFalse(ins.CLI.is_symlink())
    def test_duplicate(self):
        self.cfg['shortcut']='ALT+CTRL+C'
        with self.assertRaises(ValueError): ins.apply(self.cfg)
        self.assertEqual(ins.BINDINGS.read_text(),self.original)
    def test_existing(self):
        ins.BINDINGS.write_text('o.bind("CTRL + ALT + A", "Other", "true")\n')
        with self.assertRaises(ValueError): ins.apply(self.cfg)
        self.assertFalse(s.CONFIG.exists())
    def test_rollback(self):
        self.service.side_effect=subprocess.CalledProcessError(1,'systemctl')
        with self.assertRaises(subprocess.CalledProcessError): ins.apply(self.cfg)
        self.assertEqual(ins.BINDINGS.read_text(),self.original)
        self.assertFalse(s.CONFIG.exists())
        self.assertFalse(ins.UNIT.exists())
    def test_advanced(self):
        s.CONFIG.parent.mkdir()
        s.CONFIG.write_text('instructions="á"\n[gemini]\nmise_version="demo"\n')
        ins.apply(self.cfg)
        self.assertEqual(s.load()['gemini']['mise_version'],'demo')
        self.assertEqual(s.load()['instructions'],'á')
if __name__=='__main__':unittest.main()
