#!/usr/bin/env python3
"""Offline Stage AH launcher contract: exact inherited reference forwarding.

No JieLi toolchain, firmware generation, MIDI or flash operations: a fake
python3 executable only records launcher argv.
"""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'scripts'/'build-beta905-fm793-macos.sh'
assert SOURCE.is_file(), 'Stage AH launcher is absent'

with tempfile.TemporaryDirectory(prefix='bboy_stageAH_args_') as tmp:
    work=Path(tmp)
    (work/'scripts').mkdir()
    (work/'hardware/ac791n/reference').mkdir(parents=True)
    (work/'hardware/ac791n/build').mkdir(parents=True)
    (work/'bin').mkdir()
    dst=work/'scripts/build-beta905-fm793-macos.sh'
    shutil.copyfile(SOURCE,dst)
    dst.chmod(0o755)
    ref=work/'hardware/ac791n/reference/FM-1.fwsc'
    ref998=work/'hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc'
    ref999=work/'hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc'
    af=work/'hardware/ac791n/build/Beta904_FM792_Voice_Dedup_Review_Bundle.zip'
    af_fw=work/'hardware/ac791n/build/FM1_BBoy_Beta904_FM-1_792_VoiceDedup_REVIEW_ONLY.fwsc'
    for f in (ref,ref998,ref999,af,af_fw):f.write_bytes(b'fixture: not firmware')
    log=work/'argv.txt'
    fake=work/'bin/python3'
    fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$BB_ARGS_LOG"\n')
    fake.chmod(0o755)
    env=os.environ.copy()
    for key in ('FM1_STOCK_V15','FM1_BBOY_998','FM1_BBOY_999'):
        env.pop(key,None)
    env['BB_ARGS_LOG']=str(log)
    env['PATH']=str(work/'bin')+os.pathsep+env['PATH']

    def run(overrides=None):
        e=dict(env)
        if overrides:e.update(overrides)
        return subprocess.run(['bash',str(dst)],cwd=work,env=e,text=True,capture_output=True)

    p=run()
    assert p.returncode==0,p.stderr
    assert log.read_text().splitlines()==[
        'hardware/ac791n/tools/build_beta905_stageah.py',
        '--stock',str(ref),'--reference998',str(ref998),'--reference999',str(ref999),
    ],'launcher did not forward exact pinned reference arguments'
    print('PASS: Stage AH launcher forwards stock, 998 and 999 reference paths unchanged')

    log.unlink()
    ref998.unlink()
    p=run()
    assert p.returncode==2 and 'STOP: pinned build reference missing:' in p.stderr
    assert not log.exists(),'builder was invoked with a missing pinned reference'
    print('PASS: missing pinned reference stops BEFORE invoking Python builder')

    # Verify explicit user-provided paths are respected rather than ignored.
    chosen=work/'custom firmware references'
    chosen.mkdir()
    custom998=chosen/'FM-1 998 reference.fwsc'
    custom998.write_bytes(b'fixture')
    p=run({'FM1_BBOY_998':str(custom998)})
    assert p.returncode==0,p.stderr
    assert log.read_text().splitlines()==[
        'hardware/ac791n/tools/build_beta905_stageah.py',
        '--stock',str(ref),'--reference998',str(custom998),'--reference999',str(ref999),
    ],'explicit reference override was not quoted/forwarded correctly'
    print('PASS: custom firmware paths containing spaces are forwarded safely')

    # Stage AF review baseline remains a strict prerequisite.
    log.unlink()
    af_fw.unlink()
    p=run({'FM1_BBOY_998':str(custom998)})
    assert p.returncode==2 and not log.exists(),'missing FM792 baseline was ignored'
    print('PASS: FM792 source candidate remains a required build prerequisite')
