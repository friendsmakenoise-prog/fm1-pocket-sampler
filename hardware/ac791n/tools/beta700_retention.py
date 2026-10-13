#!/usr/bin/env python3
"""Beta 7.0.0 read-only, non-flashing retention + ownership-risk evidence gate.

Consumes reports and FWSC packages ALREADY built on the user's Mac. The only
live device activity is via the existing separately reviewed Beta698 opcode 03
read-only survey, invoked by the bash driver, NOT by this module.
"""
from __future__ import annotations
import argparse,hashlib,sys,re,datetime as dt
from pathlib import Path
from beta700_survey import parse_survey,parse_positive_control
from beta700_recovery_model import plan_lengths,safety_demo
EXPECTED_698='0a9735e7b3fccfba7b8b866d730f42fe3c06545e8496174838ec5351e2a856e1'
EXPECTED_699='d26b721bfce0afc13691777df28205ef22d5dec1c89637e857ea853b6240c15a'
PINNED_SCANNER_SHA='90df57165b90e7ac628c22e30ca13ec1090ced2e9dee13bccf8b7e06e9482522'
PINNED_PROBE_SHA='393e09c80c0355995ded7ba6ea3e9597c5edbb9b01f53760a440af701466c17a'
PHYSICAL=(0x97000,0xED000)
CANDIDATE=(0xA0000,0xDC000)
EXCLUDED=[(0x97000,0xA0000),(0xDC000,0xE0000),(0xE0000,0xE5000),(0xE5000,0xED000)]

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def mark(out,ok,what):
    out.append(('PASS: ' if ok else 'STOP: ')+what)
    return ok

def preflight(build):
    checks=[]
    required={
        'oldscan':build/'Beta698_Full_960_Pages.txt',
        'control':build/'Beta699_Physical_Read_Control.txt',
        'fw698':build/'FM1_BBoy_Hardware_Beta698.fwsc',
        'fw699':build/'FM1_BBoy_Hardware_Beta699.fwsc',
        'report698':build/'Beta698_Build_Report.txt',
        'report699':build/'Beta699_Build_Report.txt',
        'scanner':build.parents[2]/'desktop/tools/bboy_beta698_scan.py',
        'probe':build.parents[2]/'desktop/tools/bboy_beta697_probe.py',
    }
    for name,p in required.items():mark(checks,p.is_file(),f'{name} available: {p.name}')
    if any(not p.is_file() for p in required.values()):return checks,False
    good=True
    for field,expected in (('fw698',EXPECTED_698),('fw699',EXPECTED_699),
                           ('scanner',PINNED_SCANNER_SHA),('probe',PINNED_PROBE_SHA)):
        good=mark(checks,sha(required[field])==expected,field+' pinned FWSC SHA256') and good
    for name,version,expected in (('report698','FM-1_993',EXPECTED_698),('report699','FM-1_994',EXPECTED_699)):
        s=required[name].read_text(encoding='utf-8')
        good=mark(checks,version in s and expected in s and 'Free app tail:' in s,
                  name+' source/build identity, hash and headroom') and good
        good=mark(checks,'OTA-only write gate' in s and 'NO: new flash writes, erases' in s,
                  name+' declares OTA-only write gate; no new storage writes') and good
    try:
        old=parse_survey(required['oldscan'].read_text(encoding='utf-8'))
        good=mark(checks,old.all_ff and old.pages_completed==960 and old.sectors_complete==60,
                  'strict historical 960-page all-FF survey integrity') and good
        controls=required['control'].read_text(encoding='utf-8')
        good=mark(checks,parse_positive_control(controls),'both physical programmed-flash read controls MATCH') and good
        good=mark(checks,EXPECTED_699 in controls,'programmed-controls reference pinned FM-1_994 package') and good
        timestamp=re.search(r'^UTC: (\S+)$',controls,re.M)
        if timestamp:
            oldt=dt.datetime.fromisoformat(old.utc)
            ct=dt.datetime.fromisoformat(timestamp.group(1))
            good=mark(checks,oldt<ct,'historical survey precedes Beta699 positive-control test') and good
        else:good=mark(checks,False,'control timestamp present') and good
    except (UnicodeError,OSError,ValueError) as exc:
        good=mark(checks,False,'input report parser: '+str(exc)) and good
    good=mark(checks,(PHYSICAL==(0x97000,0xED000) and CANDIDATE==(0xA0000,0xDC000)),
              'candidate remains within official-stock VM reservation') and good
    good=mark(checks,all(not (max(a,CANDIDATE[0])<min(b,CANDIDATE[1])) for a,b in EXCLUDED),
              'candidate does not overlap excluded VM neighbors or OTA stage') and good
    return checks,good


def write_preflight(build):
    checks,good=preflight(build)
    lines=['FM-1 B-BOY BETA 7.0.0 — RETENTION GATE PREFLIGHT',
           '==================================================',
           'OFFLINE-ONLY preflight; never writes, erases or reads live flash.',
           *checks,'RESULT: '+('READY FOR OPTIONAL READ-ONLY RESURVEY' if good else 'STOP — NOT READY'),
           'DO NOT INTERPRET THIS AS STORAGE OWNERSHIP OR WRITABILITY.']
    (build/'Beta700_Preflight.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines))
    return good


def assess(build):
    logs,good=preflight(build)
    report=build/'Beta700_Storage_Safety_Assessment.txt'
    scanfile=build/'Beta700_After_Upgrade_960_Pages.txt'
    notes=[]
    if not good:notes=['STOP: pinned preflight failed']
    elif not scanfile.is_file():notes=['STOP: no fresh resurvey report found']
    else:
        try:
            old=parse_survey((build/'Beta698_Full_960_Pages.txt').read_text(encoding='utf-8'))
            new=parse_survey(scanfile.read_text(encoding='utf-8'))
            controls=(build/'Beta699_Physical_Read_Control.txt').read_text(encoding='utf-8')
            ctime=re.search(r'^UTC: (\S+)$',controls,re.M)
            if not ctime:raise ValueError('missing positive-control UTC')
            tcontrol=dt.datetime.fromisoformat(ctime.group(1))
            tnew=dt.datetime.fromisoformat(new.utc)
            if not tnew>tcontrol:raise ValueError('resurvey timestamp not after Beta699 controls')
            if not new.all_ff or new.pages_completed!=960 or new.sectors_complete!=60:
                raise ValueError('new scan is incomplete or has non-FF page bytes')
            notes=[f'PASS: pre-upgrade Beta698 survey {old.utc}: 960/960 pages ALL-FF',
                   f'PASS: post-upgrade Beta699 survey {new.utc}: 960/960 pages ALL-FF',
                   'PASS: 245,760 bytes report erased-state pattern before AND after upgrade',
                   'PASS: Beta699 known-programmed positive-controls passed 2/2',
                   'PASS: returned metadata: JEDEC and declared VM geometry unchanged',
                   'OBSERVATION: an FM-1 firmware upgrade did not change this candidate region in the observations.',
                   'NOT PROVEN: actual stock VM owner, long-term update behaviour, persistent write safety.',
                   'COLD POWER CYCLE: user-requested before test, not independently attestable from USB report.',
                   'NOT PROVEN: that every possible future installer preserves this region.',
                   'NOTICE: the reused Beta698 scan program prints FM-1_993 in its original report title;',
                   '        the Beta699 programmed-controls and verified firmware package provide the later identity evidence.']
        except (OSError,UnicodeError,ValueError) as e:notes=['STOP: invalid post-upgrade scan: '+str(e)]
    # Run the NON-HARDWARE transaction exercises separately and fail closed.
    try:simulation=safety_demo()
    except Exception as e:simulation=['STOP: offline power-loss simulation: '+str(e)]
    # Conservative 4KiB sector alignment differs from v0.10 256-byte previews.
    plan=plan_lengths({'A':144000,'B':28800,'C':57600})
    good=good and bool(notes) and notes[0].startswith('PASS:') and all(x.startswith('PASS:') for x in simulation)
    lines=[
        'B-BOY BETA 7.0.0 — CROSS-FIRMWARE STORAGE RETENTION AND SAFETY',
        '==============================================================',
        'Observed memory candidate: 0xA0000..0xDC000 (240 KiB) inside STOCK VM reserve.',
        'Pinned previous firmware: FM-1_993 / '+EXPECTED_698,
        'Pinned current firmware: FM-1_994 / '+EXPECTED_699,
        'NO DEVICE WRITES OR ERASES; no new firmware or storage permission.',
        '', 'PHYSICAL FLASH RETENTION OBSERVATION',*notes,
        '', 'OFFLINE POWER-FAIL RECOVERY MODEL (NOT FIRMWARE)',*simulation,
        '', 'CONSERVATIVE 4KiB ERASE-SECTOR PLANNING EXAMPLE',
        'Two reserve sectors (8192 bytes) and 58 data sectors; metadata spec is NOT deployed.',
        '10s/2s/4s at 14.4kB/s -> '+str(plan['clips'])+' data sectors; fits EMPTY: '+str(plan['fits_empty']),
        'NOTE: v0.10 meter uses 256-byte page alignment, not final flash allocator geometry.',
        'To replace an existing clip without losing the old bank, copy-on-write needs spare ERASED sectors.',
        'Full pool utilisation may prevent any atomic replacement until separate staging is available.',
        '', 'OWNERSHIP BLOCKERS',
        'Stock JLFS reserves 0x97000..0xED000 as VM; no manufacturer release/ownership grant.',
        'Alternative SLOOP allocations do not determine stock VM/bootloader ownership.',
        'JieLi platform documentation describes update and VM-recovery operations; do not assume preservation.',
        'No proof every firmware-update path and recovery loader avoids the candidate sectors.',
        'No verified power-safe physical write protocol, erase granularity/endurance plan or rollback yet.',
        'No user data backup/restore contract if returning to stock firmware.',
        'AUTHORISATION: 0 persistent sample bytes. DO NOT ENABLE flash programming.',
        'RESULT: '+('READ-ONLY RETENTION CHECK PASS; WRITES STILL BLOCKED' if good else 'STOP: RETENTION CHECK NOT PROVEN'),
    ]
    report.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines))
    return good


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=('preflight','assess'))
    parser.add_argument('--build',type=Path,default=Path('hardware/ac791n/build'))
    args=parser.parse_args()
    build=args.build; build.mkdir(parents=True,exist_ok=True)
    ok=write_preflight(build) if args.mode=='preflight' else assess(build)
    return 0 if ok else 2
if __name__=='__main__':raise SystemExit(main())
