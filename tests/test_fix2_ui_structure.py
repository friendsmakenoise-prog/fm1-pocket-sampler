#!/usr/bin/env python3
"""Portable zero-device structural checks; run with python3 tests/test_fix2_ui_structure.py"""
import ast,importlib.util
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'scripts/install-companion-fm804-v1441-direct.py'
spec=importlib.util.spec_from_file_location('fix2',p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
base='''class ProjectSyncTab:
    def __init__(self,tabs,root,bank):
        self.root=root
        self.frame=tabs
        self.buttons=[];self.working=False
        self.in_var=1;self.out_var=2
        def nested_button():
            return 1
        ###EVENT_CODE###
    def refresh(self): pass
    def _poll(self): pass
    def _ports(self): return self.in_var,self.out_var
'''
for event in ('self.root.after(180,self.refresh)', 'self.root.after(200,self.refresh)', 'pass'):
 src=base.replace('###EVENT_CODE###',event)
 out=m.patch_projectui(src)
 assert ast.parse(out)
 assert out.count('attach_restore_ui(self)')==1
 assert event in out
 assert src==out.replace('        # FM803_RESTORE_UI_01440: verified 803/804 RAM restore; existing controls unchanged.\n        from bboy_restore_ui_803 import attach_restore_ui\n        attach_restore_ui(self)\n','')
 print('PASS source preserved:',event)
for bad in (base.replace('ProjectSyncTab','WrongTab'),base.replace('self.buttons=[]','buttons=[]'),base.replace('def _ports','def no_ports'),base.replace('        ###EVENT_CODE###','        return')):
 try:m.patch_projectui(bad.replace('###EVENT_CODE###','pass'))
 except ValueError:pass
 else:raise AssertionError('unsafe Projects / Sync layout accepted')
print('PASS 7 portable checks, no installed apps or MIDI used')
