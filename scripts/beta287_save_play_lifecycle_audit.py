#!/usr/bin/env python3
"""B287: read-only FM855 STOP/HOME/SAVE/PLAY control-flow audit.

Validates *source edges*, not an actual hardware crash, native timing, or the
project journal write. No FWSC/device/USB access and no existing file edits.
"""
from __future__ import annotations
import hashlib
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
FILES={
 'auto':'scripts/b265_live.c',
 'policy':'scripts/b265_policy.h',
 'host':'scripts/b265_policy_host.c',
 'transport':'hardware/ac791n/project/b251_transport.c',
 'flashguard':'hardware/ac791n/project/b254_flash_guard.c',
 'rebase':'scripts/beta276_fm854_drum_rebase_review.py',
}
OUTPUT='B287_SAVE_PLAY_LIFECYCLE_AUDIT_REVIEW_ONLY.zip'

def guard(cond,label):
    if not cond:raise ValueError('STOP B287: '+label)

def sha(data:bytes):
    return hashlib.sha256(data).hexdigest()

def source_checks(sources):
    c={k:s.decode() for k,s in sources.items()}
    points={
      'flash_guard_retires_core':
        'if(!b251_quiet() || !b228_hold())b250_audio_fault();' in c['flashguard'],
      'flash_wrapper_calls_quiet':
        'int __attribute__((noinline,used)) b265_flash_quiet(void)' in c['auto'] and
        'unsigned was=enabled;' in c['auto'] and
        'REASON=ok&&retired_clean()?B265_FLASH:B265_WORK;' in c['auto'],
      'native_rebase_hooks_flash_guard':
        "'b251_quiet','b265_flash_quiet'" in c['rebase'],
      'native_rebase_hooks_audio_stop':
        "'b251_quiet','b265_audio_quiet'" in c['rebase'],
      'action_is_play_or_fresh_synth_note':
        '(!notes&&buttons==4096u&&(pressed&4096u))' in c['policy'] and
        '(synth&&!buttons&&(notes&note_edge&0x07ffffffu))' in c['policy'],
      'pad_only_is_not_activation':
        'return ready&&' in c['policy'] and
        'bb52_pad_velocity' not in c['policy'],
      'permit_retry_after_flash':
        '(!attempted||REASON==B265_FLASH)' in c['auto'],
      'poll_uses_fresh_action':
        'b265_action(READY==B265_READY' in c['auto'] and
        'if(!writer_active()&&quiet_music())launch();' in c['auto'],
      'launch_require_clean_retirement':
        'if(restart&&(!retired_clean()||REASON!=B265_FLASH||POWER_INV!=~expected))' in c['auto'],
      'launch_uses_audio_stop':
        'LAUNCHING=1;bb_audio_stop();LAUNCHING=0;' in c['auto'],
      'launch_requires_core_start':
        'if(!b251_start_review()||HELD)b250_audio_fault();' in c['auto'],
      'transport_held_and_canary':
        'if(!parked || !held){failed=1;return 0;}' in c['transport'] and
        'if(b228_stack[i]!=MARK){failed=1;return 0;}' in c['transport'],
      'no_auto_retry_after_nonflash_retirement':
        '(!attempted||REASON==B265_FLASH)' in c['auto'] and
        'if(failed)return B265_WORK;' in c['auto'],
      'explicit_select_boot_disable':
        '(bb145_irq_in[1]&8u)' in c['auto'] and 'DISABLED=1;' in c['auto'],
    }
    guard(all(points.values()), 'FM855 control-source edge(s) changed: '+
          ', '.join(k for k,v in points.items() if not v))
    return points

def host_policy_test(sources):
    with tempfile.TemporaryDirectory(prefix='b287-host-') as temporary:
        folder=Path(temporary)
        (folder/'b265_policy.h').write_bytes(sources['policy'])
        (folder/'b265_policy_host.c').write_bytes(sources['host'])
        binary=folder/'policy_check'
        cmd=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',
             str(folder/'b265_policy_host.c'),'-o',str(binary)]
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
        guard(p.returncode==0,'host policy compilation failed: '+(p.stderr or p.stdout)[-600:])
        p=subprocess.run([str(binary)],capture_output=True,text=True,timeout=30)
        guard(p.returncode==0 and 'PASS:' in p.stdout,
              'original policy host regression failed: '+p.stdout+' '+p.stderr)
        return p.stdout.strip()

def inspect(root=ROOT, compile_host=True):
    files={key:(root/path).read_bytes() for key,path in FILES.items()}
    checks=source_checks(files)
    host=host_policy_test(files) if compile_host else 'SKIPPED - source-only test'
    return {
      'status':'PASS B287 READ-ONLY SAVE->PLAY SOURCE/LIFECYCLE AUDIT - NO FWSC',
      'source_check_count':len(checks),
      'source_checks':checks,
      'source_sha256':{key:sha(data) for key,data in files.items()},
      'host_policy_result':host,
      'owner_hardware_repro':[
        'FM855, transport STOP, HOME, SAVE',
        'FLASH SAVED visible; menus still responsive',
        'press PLAY: LEDs off and device resets',
      ],
      'diagnostic_interpretation':[
        'B265 allows a PLAY-edge auto-core launch after B265_FLASH retirement',
        'B265 launch can reach b250_audio_fault if fresh core start fails',
        'A source-consistent path is NOT proof that this caused the hardware reset',
        'Need matched PLAY-without-SAVE control and CPU1 state BEFORE SAVE',
        'Inspect save journal and watchdog/PLAY path independently',
      ],
      'device_access':False,
      'firmware_generated':False,
      'flash_approved':False,
      'physical_root_cause_confirmed':False,
    }

def main():
    BUILD.mkdir(parents=True,exist_ok=True)
    out=BUILD/OUTPUT
    receipt={'status':'STOP B287: review incomplete', 'device_access':False,
             'firmware_generated':False,'flash_approved':False}
    try:
        receipt=inspect()
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        receipt['status']='STOP B287: '+str(exc)
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('receipt.json',json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        z.writestr('HARDWARE_ISOLATION_CHECKLIST.txt',
             'B287 SOURCE AUDIT ONLY. Do not stress-test or repeatedly SAVE while unstable.\n'
             'Keep a verified complete-project backup and exact FM854 rollback.\n'
             'Potential later controlled tests, with explicit user approval:\n'
             'A. On backed-up disposable project, fresh boot -> STOP/HOME/PLAY (NO SAVE).\n'
             'B. Separate fresh boot -> STOP/HOME/SAVE -> FLASH SAVED -> PLAY.\n'
             'Record CPU footer BEFORE SAVE and BEFORE PLAY, LED/reset, SAVE persistence.\n'
             'Compare A vs B under identical project/CPU1 initial state.\n'
             'Do not assume WATCHDOG reset vs power/audio fault from dark LEDs.\n')
    with zipfile.ZipFile(out) as z:
        guard(z.testzip() is None,'written review archive integrity')
    print(receipt['status'])
    print('UPLOAD:',out)
    print('NO FWSC / NO DEVICE ACCESS / NO FLASH')
    return int(receipt['status'].startswith('STOP'))

if __name__=='__main__':
    raise SystemExit(main())
