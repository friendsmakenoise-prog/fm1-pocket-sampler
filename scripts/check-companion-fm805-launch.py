#!/usr/bin/env python3
"""Diagnose launch permission of Stage BI Companion 0.14.42, safely repair x-bit.

Only touches launcher of exact provisioner1442 bundle when missing executable bit.
If a repair changes launcher's file mode, re-signs the *same* app ad-hoc.
Never touches Gatekeeper, quarantine, TCC, MIDI, firmware, other Companion apps.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import plistlib
import stat
import subprocess
import sys

EXPECTED_NAME='B-Boy Companion FM805 Provisioner Lab.app'
DEFAULT_APP=Path.home()/'Applications'/EXPECTED_NAME


def call(argv, timeout=25):
    try:
        result=subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return {'exit':result.returncode,'stdout':result.stdout.strip()[-1800:],
                'stderr':result.stderr.strip()[-1800:]}
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return {'exit':None,'error':str(exc)}


def inspect(app:Path):
    if app.name!=EXPECTED_NAME or app.is_symlink() or not app.is_dir():
        raise ValueError('STOP: expected installed Stage BI Companion in ~/Applications; path invalid: '+str(app))
    plist=app/'Contents'/'Info.plist'
    with plist.open('rb') as fh: info=plistlib.load(fh)
    ident=info.get('CFBundleIdentifier','')
    if not isinstance(ident,str) or not ident.endswith('.provisioner1442'):
        raise ValueError('STOP: unrecognised bundle identifier; no changes to app: '+str(ident))
    exe=info.get('CFBundleExecutable')
    if not isinstance(exe,str) or not exe or Path(exe).name!=exe or exe in ('.','..'):
        raise ValueError('STOP: invalid CFBundleExecutable; no changes to app: '+repr(exe))
    path=app/'Contents'/'MacOS'/exe
    if path.is_symlink() or not path.is_file():
        raise ValueError('STOP: launcher is missing/not a regular file; no changes: '+str(path))
    st=path.stat()
    return path, {'bundle_id':ident,'executable_name':exe,'launcher_path':str(path),
                  'launcher_mode':oct(stat.S_IMODE(st.st_mode)),
                  'owner_executable':bool(st.st_mode & stat.S_IXUSR),
                  'any_executable':bool(st.st_mode & 0o111)}


def run(app:Path, repair=False):
    launcher, details=inspect(app)
    out={'target_app':str(app),'action':'repair' if repair else 'check', **details}
    out['signature_before']=call(['codesign','--verify','--deep','--verbose=2',str(app)])
    out['quarantine']=call(['xattr','-p','com.apple.quarantine',str(app)])
    # macOS refuses an app whose Contents/MacOS launcher has no execute bit.
    # Parent directories should have search permission; do not change whole tree.
    for p in (app,app/'Contents',app/'Contents'/'MacOS'):
        if not os.access(p,os.X_OK):out.setdefault('directory_problems',[]).append(str(p))
    out['changed']=False
    if repair and not (launcher.stat().st_mode & stat.S_IXUSR):
        mode=stat.S_IMODE(launcher.stat().st_mode)
        launcher.chmod(mode | stat.S_IXUSR)
        out['changed']=True
        out['repair']='Restored user execute bit only on verified Stage BI launcher'
        # The original 0.14.42 installer uses an ad-hoc signature. Preserve its model.
        out['resign']=call(['codesign','--force','--deep','--sign','-',str(app)])
        if out['resign']['exit']!=0:
            out['result']='STOP: launch bit repaired, signing failed; app should not be opened yet'
            return out,2
    out['signature_after']=call(['codesign','--verify','--deep','--verbose=2',str(app)])
    if out['signature_after']['exit'] not in (0,None):
        out['result']='STOP: code signature validation failed; do not change system security settings'
        return out,2
    if not (launcher.stat().st_mode & stat.S_IXUSR):
        out['result']='Launcher lacks user execute permission; run with --repair'
        return out,1
    if out.get('directory_problems'):
        out['result']='App folder traversal permission issue; no broad chmod attempted'
        return out,2
    if out['quarantine']['exit']==0:
        out['result']='Launcher/signature OK; macOS quarantine is present. Use Apple System Settings > Privacy & Security > Open Anyway only if you trust this app.'
    else:
        out['result']='Launcher/signature OK. Open the app directly from ~/Applications rather than a previously pinned Dock icon; if blocked, share exact error.'
    return out,0


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    m=ap.add_mutually_exclusive_group(required=True)
    m.add_argument('--check',action='store_true')
    m.add_argument('--repair',action='store_true')
    ap.add_argument('--app',type=Path,default=DEFAULT_APP)
    a=ap.parse_args()
    try: report,exitcode=run(a.app.expanduser(),repair=a.repair)
    except Exception as exc:
        report={'result':'STOP: '+str(exc),'action':'repair' if a.repair else 'check'}
        exitcode=2
    print(json.dumps(report,indent=2))
    print('\n'+report['result'])
    return exitcode
if __name__=='__main__':sys.exit(main())
