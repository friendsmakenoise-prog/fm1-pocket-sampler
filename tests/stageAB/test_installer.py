import hashlib,importlib.util,unittest,plistlib,sys,tempfile,zlib,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
P=ROOT/'scripts/install-companion-crate-lab-v1436.py'
spec=importlib.util.spec_from_file_location('installer_stageab',P)
ins=importlib.util.module_from_spec(spec);sys.modules[spec.name]=ins;spec.loader.exec_module(ins)
fix=ROOT/'tests/stageAB/fixtures'
class InstallerTest(unittest.TestCase):
 def test_frozen_stageAA_fingerprints(self):
  self.assertEqual(hashlib.sha256(zlib.decompress((fix/'v1435_main.py.zlib').read_bytes())).hexdigest(),ins.EXPECTED['bboy_companion.py'])
  for name,expected in ins.EXPECTED.items():
   if name=='bboy_companion.py':continue
   self.assertEqual(hashlib.sha256((fix/name).read_bytes()).hexdigest(),expected,name)
 def test_clone_does_not_change_source(self):
  with tempfile.TemporaryDirectory() as d:
   tmp=pathlib.Path(d);src=tmp/'Source.app';rt=src/'Contents/Resources/CompanionRuntime';rt.mkdir(parents=True)
   (rt/'bboy_companion.py').write_bytes(zlib.decompress((fix/'v1435_main.py.zlib').read_bytes()))
   for name in ins.EXPECTED:
    if name!='bboy_companion.py':(rt/name).write_bytes((fix/name).read_bytes())
   with (src/'Contents/Info.plist').open('wb') as f:plistlib.dump({'CFBundleIdentifier':'org.example.crate'},f)
   before={n:ins.digest(rt/n) for n in ins.EXPECTED}
   changes=ins.prepare(src)
   dst=tmp/'Lab.app';ins.install(src,changes,dst)
   self.assertEqual(before,{n:ins.digest(rt/n) for n in ins.EXPECTED})
   target=dst/'Contents/Resources/CompanionRuntime'
   self.assertIn('Companion 0.14.36',(target/'bboy_companion.py').read_text())
   self.assertIn('rehearse_a',(target/'bboy_crate.py').read_text())
   self.assertEqual(ins.digest(target/'bboy_devicelink.py'),ins.EXPECTED['bboy_devicelink.py'])
   self.assertTrue((target/'bboy_transferlab.py').is_file())
   with self.assertRaises(ValueError):ins.install(src,changes,dst)
 def test_ui_smoke(self):
  sys.path.insert(0,str(ROOT/'companion'))
  try:
   import tkinter as tk
   from tkinter import ttk
   import bboy_crate
   try:root=tk.Tk()
   except tk.TclError:return
   try:
    root.withdraw();tabs=ttk.Notebook(root);d=ttk.Frame(tabs);tabs.add(d,text='Sample')
    c=bboy_crate.CrateHome(tabs,root,{'sample':d},tk.StringVar(value='/tmp'),tk.StringVar(value='A'),tk.StringVar(value='ok'))
    self.assertIn('locked',c.lab_status.get().lower())
    c.rehearse_a();self.assertIn('NOT READY',c.lab_status.get());root.update()
   finally:root.destroy()
  finally:sys.path.pop(0)
if __name__=='__main__':unittest.main()
