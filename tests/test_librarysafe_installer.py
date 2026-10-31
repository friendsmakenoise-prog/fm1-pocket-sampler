import ast
import importlib.util
import os
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile
import types
import unittest
import zipfile

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/install-companion-fm805-librarysafe.py'
spec=importlib.util.spec_from_file_location('libraryfix',SCRIPT)
fix=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fix)
FIXTURE=Path(__file__).resolve().parent/'fixtures/FM805_python_modules.zip'
SOURCE='''from pathlib import Path
from tkinter import ttk, filedialog, messagebox
import bboy_banklibrary as banklibrary
class Companion:
    def __init__(self):
        self.library_root=Path.home()/'Documents'/'FM1 B-Boy'/'Bank Library'
    def _build_ui(self):
        ttk.Button(library_bottom,text='Refresh',command=self._refresh_library).pack(side='left')
    def _refresh_library(self):
        self.library_entries=banklibrary.entries(self.library_root)
        values=[f'{meta["name"]} · {meta["created_utc"][:16]}' for _path,meta in self.library_entries]
        self.library_combo['values']=values
        if values:self.library_combo.current(0)
        else:self.library_choice.set('')
    def _refresh_recordings(self):
        self.recording_entries=sorted(self.recording_root.glob('B-Boy_*.wav'),reverse=True)[:100] if self.recording_root.is_dir() else []
        self.recording_combo['values']=[file.name for file in self.recording_entries]
    def save_library(self):
        return banklibrary.snapshot(dest,self.library_root,self.library_name.get())
    def restore_library(self):
        return banklibrary.restore(folder,dest)

def main():
    root.title('B-BOY // THE CRATE · Companion 0.14.42 · FM-1_805 Provisioner Lab')
'''
class Combo(dict):
    def current(self,i):self.selected=i
class Var:
    def __init__(self): self.value=None
    def set(self,v):self.value=v
class TestFix(unittest.TestCase):
    def app(self,path):
        app=path/fix.SRC_NAME
        rt=app/'Contents/Resources'
        rt.mkdir(parents=True)
        (app/'Contents/MacOS').mkdir()
        (app/'Contents/MacOS/BBoyCompanion').write_bytes(b'fake native binary')
        (rt/'bboy_companion.py').write_text(SOURCE)
        with zipfile.ZipFile(FIXTURE) as z:
            for n in z.namelist():(rt/n).write_bytes(z.read(n))
        info={'CFBundleIdentifier':'org.example.test.provisioner1442.micsafe1442',
              'CFBundleExecutable':'BBoyCompanion',
              'NSMicrophoneUsageDescription':'For optional recording'}
        with (app/'Contents/Info.plist').open('wb') as f:plistlib.dump(info,f)
        return app
    def test_syntax_and_anchors(self):
        patched=fix.patch_main(SOURCE).decode()
        ast.parse(patched)
        self.assertIn('except PermissionError:',patched)
        self.assertIn('Recordings folder blocked by macOS',patched)
        self.assertIn('Choose Bank Library...',patched)
        self.assertIn('def choose_bank_library',patched)
        self.assertIn('Library-Safe Lab',patched)
        self.assertEqual(patched.count('banklibrary.entries(self.library_root)'),1)
    def test_refuse_double_patch(self):
        with self.assertRaises(ValueError):fix.patch_main(fix.patch_main(SOURCE).decode())
    def test_refuse_renamed_original_handler(self):
        with self.assertRaises(ValueError):fix.patch_main(SOURCE.replace('banklibrary.entries(self.library_root)','banklibrary.entries(other)'))
    def test_refuse_missing_btn(self):
        with self.assertRaises(ValueError):fix.patch_main(SOURCE.replace("text='Refresh'","text='Reload'"))
    def test_denied_folder_nonfatal(self):
        patched=fix.patch_main(SOURCE).decode()
        class B:
            @staticmethod
            def entries(p):raise PermissionError(1,'Operation not permitted',str(p))
        namespace={'__name__':'test_patch','banklibrary':B,'Path':Path,'filedialog':types.SimpleNamespace(),
                   'messagebox':types.SimpleNamespace(),'ttk':types.SimpleNamespace()}
        exec(compile(patched.replace('import bboy_banklibrary as banklibrary','').replace('from tkinter import ttk, filedialog, messagebox',''),'test_main','exec'),namespace)
        obj=namespace['Companion'].__new__(namespace['Companion'])
        obj.library_root=Path('/protected/Documents/Bank Library')
        obj.library_combo=Combo();obj.library_choice=Var();obj.status=Var()
        obj._refresh_library()
        self.assertEqual(obj.library_entries,[])
        self.assertEqual(obj.library_choice.value,'')
        self.assertIn('blocked by macOS',obj.status.value)
        self.assertEqual(obj.library_root,Path('/protected/Documents/Bank Library'))
    def test_working_folder_restores_list(self):
        patched=fix.patch_main(SOURCE).decode()
        class B:
            @staticmethod
            def entries(p):return [(Path('bank_123'),{'name':'Old beat','created_utc':'2026-10-31T12:00'})]
        namespace={'__name__':'test_patch','banklibrary':B,'Path':Path,'filedialog':types.SimpleNamespace(),
                   'messagebox':types.SimpleNamespace(),'ttk':types.SimpleNamespace()}
        exec(compile(patched.replace('import bboy_banklibrary as banklibrary','').replace('from tkinter import ttk, filedialog, messagebox',''),'test_main','exec'),namespace)
        obj=namespace['Companion'].__new__(namespace['Companion'])
        obj.library_root=Path('/accessible')
        obj.library_combo=Combo();obj.library_choice=Var();obj.status=Var()
        obj._refresh_library()
        self.assertEqual(len(obj.library_entries),1)
        self.assertEqual(obj.library_combo.selected,0)
        self.assertIn('Old beat',obj.library_combo['values'][0])
    def test_chooser_refuses_denied_folder(self):
        patched=fix.patch_main(SOURCE).decode()
        class B:
            @staticmethod
            def entries(p):raise PermissionError('denied')
        alerts=[]
        namespace={'__name__':'test_patch','banklibrary':B,'Path':Path,
                   'filedialog':types.SimpleNamespace(askdirectory=lambda **kw:'/some/locked/folder'),
                   'messagebox':types.SimpleNamespace(showerror=lambda *args:alerts.append(args)),
                   'ttk':types.SimpleNamespace()}
        exec(compile(patched.replace('import bboy_banklibrary as banklibrary','').replace('from tkinter import ttk, filedialog, messagebox',''),'test_main','exec'),namespace)
        obj=namespace['Companion'].__new__(namespace['Companion'])
        obj.library_root=Path('/original/library');obj.status=Var()
        obj.choose_bank_library()
        self.assertEqual(obj.library_root,Path('/original/library'))
        self.assertEqual(len(alerts),1)
    def test_recordings_folder_denied_does_not_crash(self):
        patched=fix.patch_main(SOURCE).decode()
        class FakeRoot:
            def is_dir(self):return True
            def glob(self,pattern):raise PermissionError('Denied by macOS Documents privacy')
        namespace={'__name__':'test_patch','Path':Path,'banklibrary':None,'ttk':None,
                   'filedialog':None,'messagebox':None}
        exec(compile(patched.replace('import bboy_banklibrary as banklibrary','').replace('from tkinter import ttk, filedialog, messagebox',''),
                     'test_main','exec'),namespace)
        obj=namespace['Companion'].__new__(namespace['Companion'])
        obj.recording_root=FakeRoot();obj.recording_combo=Combo();obj.status=Var()
        obj._refresh_recordings()
        self.assertEqual(obj.recording_entries,[])
        self.assertEqual(obj.recording_combo['values'],[])
        self.assertIn('Recordings folder blocked',obj.status.value)
    def test_chooser_switches_only_to_readable_location(self):
        patched=fix.patch_main(SOURCE).decode()
        class B:
            @staticmethod
            def entries(p):return []
        namespace={'__name__':'test_patch','Path':Path,'banklibrary':B,'ttk':None,
                   'filedialog':types.SimpleNamespace(askdirectory=lambda **kw:'/chosen/Bank Library'),
                   'messagebox':types.SimpleNamespace()}
        exec(compile(patched.replace('import bboy_banklibrary as banklibrary','').replace('from tkinter import ttk, filedialog, messagebox',''),
                     'test_main','exec'),namespace)
        obj=namespace['Companion'].__new__(namespace['Companion'])
        obj.library_root=Path('/old');obj.library_combo=Combo();obj.library_choice=Var();obj.status=Var()
        obj.choose_bank_library()
        self.assertEqual(obj.library_root,Path('/chosen/Bank Library'))
        self.assertIn('Existing banks remain in place',obj.status.value)
    def test_identity_and_pins(self):
        with tempfile.TemporaryDirectory() as d:
            app=self.app(Path(d))
            rt,info,proposed=fix.inspect(app)
            self.assertEqual(rt.name,'Resources')
            self.assertIn(b'except PermissionError:',proposed)
    def test_reject_modified_pinned_source(self):
        with tempfile.TemporaryDirectory() as d:
            app=self.app(Path(d))
            (app/'Contents/Resources/bboy_crate.py').write_bytes(b'altered')
            with self.assertRaises(ValueError):fix.inspect(app)
    def test_reject_wrong_app_identity(self):
        with tempfile.TemporaryDirectory() as d:
            app=self.app(Path(d));p=app/'Contents/Info.plist'
            with p.open('rb') as f:obj=plistlib.load(f)
            obj['CFBundleIdentifier']='org.unknown'
            with p.open('wb') as f:plistlib.dump(obj,f)
            with self.assertRaises(ValueError):fix.inspect(app)
    def test_clone_preserves_source_audio_and_modules(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);app=self.app(base)
            (app/'Contents/Resources/special_test_audio.bin').write_bytes(b'abc123')
            rt,info,patched=fix.inspect(app)
            before=(rt/'bboy_companion.py').read_bytes()
            dst=base/fix.DST_NAME
            # Host simulation: no codesign available; binary remains intact.
            fix.install(app,dst,patched)
            self.assertEqual((rt/'bboy_companion.py').read_bytes(),before)
            self.assertEqual((dst/'Contents/Resources/special_test_audio.bin').read_bytes(),b'abc123')
            self.assertEqual((dst/'Contents/MacOS/BBoyCompanion').read_bytes(),b'fake native binary')
            for name,digest in fix.PINNED.items():
                self.assertEqual(fix.sha(dst/'Contents/Resources'/name),digest)
            with (dst/'Contents/Info.plist').open('rb') as f:new=plistlib.load(f)
            self.assertTrue(new['CFBundleIdentifier'].endswith('.librarysafe1442'))
    def test_no_overwrite_existing_app(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);app=self.app(base);rt,info,patched=fix.inspect(app)
            dest=base/fix.DST_NAME;dest.mkdir()
            with self.assertRaises(ValueError):fix.install(app,dest,patched)
if __name__=='__main__':unittest.main()
