#!/usr/bin/env python3
"""B293: independently inventory B292-accepted integrated app and FM854 rollback.

Offline, read-only preparation for a future controlled FM-1 hardware trial.
Does NOT package an FWSC, flash a device, relabel the app, or approve hardware
activation. Requires exact recorded source/emulator artifacts and rollback.
"""
from __future__ import annotations
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
NAMES={
    'b288':'B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip',
    'b290':'B290_DRUM_ONLY_FM855_DIAGNOSTIC_OVERLAY_NATIVE_REVIEW_ONLY.zip',
    'b292':'B292_INTEGRATED_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip',
    'rollback':'FM854_Beta272_RESONANT_FAST.fwsc',
}
SHAS={
    'b288':'2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37',
    'b290':'e2760aec34fdd1fc9947de5a55a75884bbf06c0f28b6238393e0735569d534fd',
    'b292':'ae54285edc46ab23d3477ec7c7c9e6c3b9842720657c18ba9f7213728e3bab52',
    'rollback':'6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf',
}
APP_SHA='3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304'
PARENT_SHA='88d4d9ed0a3f4cb9bf7aca778459f4dfde3e36aa115e3c2fbca990388b39ed0e'
ELF_SHA='c7098ca626d109dcb8fd14271f585cd5d6198f60b085a0a45a340e717f21acd5'
OUTPUT='B293_FM855_DRUM_ONLY_HARDWARE_TRIAL_PREFLIGHT_REVIEW_ONLY.zip'
RAM_MIN=3072
APP_GAP_MIN=4096
PATTERNS={
    'b288':['B288_DRUM_ONLY_NATIVE_*'],
    'b290':['B290_DRUM_NATIVE_REBASE_*'],
    'b292':['B286_FM855_DIAG_EMU_*'],
    'rollback':[],
}

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def need(ok:bool,why:str):
    if not ok:raise ValueError('STOP B293: '+why)

def locate(tag:str)->Path:
    name=NAMES[tag]
    choices=[BUILD/name,ROOT/'scripts/b276'/name,Path.home()/'Downloads'/name]
    for pattern in PATTERNS[tag]:
        choices.extend(sorted(BUILD.glob(pattern+'/'+name)))
    for p in dict.fromkeys(choices):
        if p.is_file() and not p.is_symlink() and p.stat().st_size<20_000_000:
            if sha(p.read_bytes())==SHAS[tag]:
                return p
    raise ValueError('STOP B293: exact '+tag+' archive/rollback missing or SHA drift: '+name)

def safe_zip(path:Path)->zipfile.ZipFile:
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(set(names))==len(names),
         'bad ZIP CRC or duplicate members '+path.name)
    need(not any(n.startswith('/') or '..' in n.split('/') for n in names),
         'unsafe ZIP member '+path.name)
    return z

def check_images(z288:zipfile.ZipFile,z290:zipfile.ZipFile)->dict:
    a=json.loads(z288.read('receipt.json'))
    b=json.loads(z290.read('receipt.json'))
    need(a.get('guards_pass') is True and a.get('firmware_generated') is False
         and a.get('native_static_free_ram')==5876
         and a.get('host_handoff_regression_pass') is True,
         'B288 native review acceptance')
    elf=z288.read('B288_DRUM_ONLY_FULL_NATIVE_REVIEW_ONLY.elf')
    need(sha(elf)==ELF_SHA==a['native_full_link_elf_sha256'],
         'B288 exact ELF or receipt SHA')
    need(b.get('guards_pass') is True and b.get('firmware_generated') is False
         and b.get('all_nine_calls_exclusively_patched') is True
         and b.get('auto_overlay_rebased') is True
         and b.get('resonant_fast_overlay_rebased') is True
         and b.get('static_ram_free')==5876
         and b.get('remaining_app_to_bank_gap')==166820
         and b.get('b288_elf_sha256')==ELF_SHA,
         'B290 native integrated overlay acceptance')
    base=z290.read('B288_parent_app_load.bin')
    app=z290.read('B290_REBASED_APP_BINARY_REVIEW_ONLY_DO_NOT_FLASH.bin')
    need(len(base)==182232 and sha(base)==PARENT_SHA,
         'B288 native parent application SHA')
    need(len(app)==185148 and sha(app)==APP_SHA==b['rebased_app_sha256'],
         'B290 integrated native application SHA')
    hooks=b['hook_changes']
    need(len(hooks)==9 and len({int(h['address'],16) for h in hooks})==9,
         'exact B290 nine hook changes')
    allowed={int(h['address'],16)-0x02000120+k
             for h in hooks for k in range(4)}
    need(all(i in allowed or x==y for i,(x,y) in enumerate(zip(base,app))),
         'unapproved original load-image changes')
    need(len(app)-len(base)==2916 and
         b['auto_overlay_bytes']==2688 and b['fast_filter_overlay_bytes']==228,
         'B290 appended native overlays')
    main=z288.read('main_b288.c').decode()
    guard=z288.read('b254_flash_guard.c').decode()
    auto=z290.read('b265_live.c').decode()
    need(main.count('b254_flash_guard();')==13
         and 'FLASH SAVED' in main
         and 'if(!b251_quiet() || !b228_hold())b250_audio_fault();' in guard,
         'original NOR wrappers or flash guard changed')
    need('int __attribute__((noinline,used)) b265_flash_quiet(void)' in auto
         and 'if(ok&&retired_clean())REASON=B265_FLASH;' in auto
         and 'if(!gate()[6])gate()[6]=11u;' in auto
         and 'REASON=B265_WORK;' in auto
         and 'if(restart&&(!retired_clean()||REASON!=B265_FLASH||POWER_INV!=~expected))' in auto
         and '(!attempted||REASON==B265_FLASH)' in auto
         and 'if(!writer_active()&&quiet_music())launch();' in auto,
         'post-flash worker restart policy changed')
    need(b'FM-1_994' in app and b'FM-1_855' not in app,
         'expected review-only identity placeholder changed; do not package')
    return {'native_elf_sha256':sha(elf),'integrated_app_sha256':sha(app),
            'integrated_app_bytes':len(app),
            'flash_guarded_wrapper_calls_in_source':13,
            'overlay_call_sites_checked':9,
            'static_ram_free':b['static_ram_free'],
            'static_ram_margin':b['static_ram_free']-RAM_MIN,
            'app_to_bank_gap':b['remaining_app_to_bank_gap'],
            'automatic_launch_policy_source_checked':True,
            'installed_firmware_verified':False}

def check_b292(z:zipfile.ZipFile)->dict:
    r=json.loads(z.read('receipt.json'))
    need(r.get('guards_pass') is True and
         r.get('emulator_cases_passed')==3 and
         r.get('firmware_generated') is False and
         r.get('flash_approved') is False and
         r.get('program_app_sha256')==APP_SHA and
         r.get('hardware_timing_proven') is False,
         'B292 exact emulator acceptance')
    cases=r['cases']
    need([c['name'] for c in cases]==[
          'serial_silent_32','cpu1_silent_32','cpu1_silent_then_flash_quiet'],
         'B292 test roster changed')
    for c in cases:
        need(c['returncode']==0 and c['case_pass'] is True and
             c['trace_budget_exhausted'] is False and
             c['breakpoint_events']<64 and
             sha(z.read(c['name']+'.log'))==c['log_sha256'],
             'B292 raw log or case result mismatch: '+c['name'])
        w=c['words']
        need(w['phase']==5 and w['additional_renders']==31 and
             w['silence_confirmed']==1 and w['nonzero']==0 and
             w['first_failure']==0 and
             w['audio_hash']==w['audio_hash_before_stop'] and
             not c['breakpoint_hits'].get('b250_audio_fault'),
             'B292 native silent result mismatch: '+c['name'])
    serial,active,flash=cases
    need(serial['words']['seq']==serial['words']['ack']==serial['words']['joins']==0,
         'B292 serial control not zero-job')
    for c in (active,flash):
        w=c['words']
        need(w['seq']==w['ack']==w['joins']==128 and
             w['retired']==1 and w['held']==1 and
             w['audio_hash']==serial['words']['audio_hash'] and
             w['voice_hash']==serial['words']['voice_hash'] and
             w['drum_voice_hash']==serial['words']['drum_voice_hash'],
             'B292 active CPU1 completion/parity')
    need(flash['words']['flash_quiet_result']==1 and
         flash['words']['reason_before_audio_stop']==2 and
         flash['test_flash_quiet_calls']==1 and
         active['test_flash_quiet_calls']==0,
         'B292 real flash-quiet helper retirement')
    return {'cases_passed':3,'silent_render_blocks_per_case':32,
            'worker_jobs_per_CPU1_case':128,
            'first_failure_count':0,'flash_quiet_result':1,
            'post_flash_natural_play_relaunch_tested':False,
            'flash_erase_write_journal_tested':False}

def report()->dict:
    paths={tag:locate(tag) for tag in NAMES}
    with safe_zip(paths['b288']) as a,safe_zip(paths['b290']) as b,safe_zip(paths['b292']) as c:
        image=check_images(a,b)
        emulator=check_b292(c)
    return {'status':'PASS B293 EXACT NATIVE+EMULATOR+ROLLBACK INVENTORY - REVIEW ONLY',
        'guards_pass':True,'prerequisites_verified_sha256':dict(SHAS),
        'image':image,'emulator':emulator,
        'known_good_rollback_present_on_mac':True,
        'known_good_rollback_installed_on_device':False,
        'owner_project_backup_verified':False,
        'COMPANION_restore_tested_for_new_build':False,
        'physical_render_deadline_proven':False,
        'new_firmware_identity_assigned':False,
        'fwsc_generated':False,'firmware_generated':False,
        'flash_approved':False,'device_access':False,
        'hardware_trial_approved':False,
        'runtime_idle_RESET_root_cause_proven':False}

def run()->int:
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B293_HARDWARE_PREFLIGHT_',dir=BUILD))
    result={'status':'STOP B293: preflight not completed',
            'guards_pass':False,'device_access':False,
            'fwsc_generated':False,'firmware_generated':False,
            'flash_approved':False}
    try:
        result=report()
    except (Exception,SystemExit) as e:
        import traceback
        result['status']='STOP B293: '+str(e)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    checklist=(
        'B293 READ-ONLY PREFLIGHT. NO FLASHABLE FWSC WAS PRODUCED.\n'
        'PASS only confirms exact reviewed app, emulator evidence, and a local\n'
        'known-good FM854 rollback file. It does NOT verify the hardware.\n'
        'BEFORE any future candidate: verify full Companion backup, restore\n'
        'on a disposable project, exact FWSC UFW/JLFS CRC and bank preservation,\n'
        'USB identity, native CPU0/CPU1 deadlines, auto-launch after PLAY,\n'
        'STOP/flash/SAVE/idle watchdog behaviour and owner approval of SHA.\n'
        'Do not repeatedly SAVE an unbacked project to provoke a reset.\n')
    (out/'HARDWARE_TRIAL_OUTSTANDING_GATES.txt').write_text(checklist)
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for item in sorted(out.iterdir()):
            if item!=dest:z.write(item,item.name)
    with zipfile.ZipFile(dest) as z:need(z.testzip() is None,'review output ZIP CRC')
    print(result['status'])
    print('UPLOAD:',dest)
    print('NO FWSC / NO HARDWARE ACCESS / DO NOT FLASH')
    return 0 if result['guards_pass'] else 1

if __name__=='__main__':
    raise SystemExit(run())
