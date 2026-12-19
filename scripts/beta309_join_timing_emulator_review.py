#!/usr/bin/env python3
"""B309: exact B301/B307 dual-core join-vs-CPU1 completion emulator review.

Trace actual native CPU0 join, CPU1 compute-success and drum snapshot PCs
in the existing B286 nine-case emulator. Avoids changing native target bytes.
Emulator global step counts are NOT hardware TIMER ticks, milliseconds, or
calibrated per-core cycles; compute-success is before the CPU1 ACK publication.
No firmware packaging, USB, hardware access or flash permission.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta308_two_voice_emulator_compare as old

BUILD=ROOT/'hardware/ac791n/build'
OUTPUT='B309_CPU0_JOIN_CPU1_SUCCESS_EMULATOR_REVIEW_ONLY.zip'
TRACE=('bb_fm_render','b251_compute','b275_worker','b275_snapshot',
       'b283_note_digest','b250_audio_fault','b309_join','b309_cpu1_success')
CASES=('parallel_4','parallel_16','parallel_4_retrigger',
       'parallel_16_retrigger','parallel_digest_fault')
EVENT=re.compile(r'^break c([01]) pc=0x([0-9a-fA-F]+) \[(\d+)\]',re.M)
RESULTS={}

def sha(content:bytes)->str:
    return hashlib.sha256(content).hexdigest()

def need(condition:bool,reason:str):
    if not condition:
        raise ValueError('STOP B309: '+reason)

def compute_success_pc(disassembly:str,entry:int)->int:
    """Locate the one native success-return marker after output digest."""
    match=re.search(r'^b251_compute:\s*$([\s\S]*?)(?=^\S[^\n]*:\s*$)',
                    disassembly,re.M)
    need(match is not None,'b251_compute text section absent')
    section=match.group(1)
    need('call' in section and '<b275_worker' in section and
         '<b275_output_digest' in section,
         'compute function no longer calls original drum/output digest')
    markers=[int(x,16) for x in re.findall(
        r'^\s*([0-9a-f]+):[^\n]*?\br0 = 1\s*$',section,re.M)]
    need(len(markers)==1 and entry<markers[0]<entry+96,
         'ambiguous or relocated CPU1 compute-success PC')
    return markers[0]

def native_markers(candidate:bool)->dict:
    """Resolve symbol PCs separately; no B301 address reused in B307."""
    if candidate:
        with zipfile.ZipFile(old.locate()) as z:
            dis=z.read('text_disassembly.txt').decode()
            sy=old.native.symbols(z.read('symbols.txt').decode())
    else:
        with zipfile.ZipFile(old.reference.locate()) as z:
            dis=z.read('text_disassembly.txt').decode()
            sy=old.native.symbols(z.read('symbols.txt').decode())
    entry=old.native.sym(sy,'b251_compute')
    join=old.native.sym(sy,'join')
    success=compute_success_pc(dis,entry)
    need(join!=success and 0x02000000<join<0x02040000 and
         0x02000000<success<0x02040000,
         'invalid CPU0 join/CPU1 completion trace addresses')
    return {'b309_join':join,'b309_cpu1_success':success}

def ref_fixture():
    image,headers,aliases,pcs=old.reference.native_fixture()
    pcs.update(native_markers(False))
    return image,headers,aliases,pcs

def new_fixture():
    image,headers,aliases,pcs=old.candidate_fixture()
    pcs.update(native_markers(True))
    return image,headers,aliases,pcs

def read_trace(log:str,pcs:dict,case:str)->dict:
    """Extract actual breakpoint global emulated instruction counters."""
    events=[(int(c),int(a,16),int(t)) for c,a,t in EVENT.findall(log)]
    need(events and len(events)<64,'missing or exhausted emulator trace '+case)
    need(all(events[i][2]<=events[i+1][2]
             for i in range(len(events)-1)),
         'nonmonotone emulator event counter '+case)
    sequences={}
    core={'b275_snapshot':0,'b251_compute':1,
          'b309_cpu1_success':1,'b309_join':0,'b275_worker':1}
    for key,cpu in core.items():
        need(key in pcs,'trace PC absent '+key)
        sequences[key]=[t for c,p,t in events if c==cpu and p==pcs[key]]
    expected=1 if case=='parallel_digest_fault' else 4
    # Digest fault may interrupt after the first job; derive actual count.
    if case=='parallel_digest_fault':
        expected=len(sequences['b309_join'])
        need(expected>=1,'digest-fault join not executed')
    for key,ticks in sequences.items():
        need(len(ticks)==expected,
             case+' '+key+' breakpoint count '+str(len(ticks))+' expected '+str(expected))
    records=[]
    for i in range(expected):
        snap=sequences['b275_snapshot'][i]
        start=sequences['b251_compute'][i]
        worker=sequences['b275_worker'][i]
        done=sequences['b309_cpu1_success'][i]
        join=sequences['b309_join'][i]
        need(snap<start<worker<done and snap<join,
             case+' worker/submit ordering at job '+str(i+1))
        if i+1<expected:
            need(max(join,done)<sequences['b275_snapshot'][i+1],
                 case+' next-job ordering at job '+str(i+1))
        records.append({'job':i+1,'snapshot':snap,'cpu1_compute_start':start,
                        'cpu1_worker_start':worker,'cpu1_compute_success':done,
                        'cpu0_join_entry':join,
                        'snapshot_to_join_global_steps':join-snap,
                        'cpu1_compute_span_global_steps':done-start,
                        'join_minus_compute_success_global_steps':join-done,
                        'join_before_compute_success':join<done})
    return {'jobs':records,'breakpoint_events':len(events),
            'compute_success_is_before_ack':True,
            'global_emulator_steps_not_calibrated_time':True}

def make_timing_archive(ref_zip:Path,new_zip:Path,old_pcs:dict,new_pcs:dict):
    cases={}
    with zipfile.ZipFile(ref_zip) as zr,zipfile.ZipFile(new_zip) as zn:
        need(zr.testzip() is None and zn.testzip() is None,
             'inner emulator ZIP integrity')
        for name in CASES:
            a=read_trace(zr.read(name+'.log').decode(errors='replace'),old_pcs,name)
            b=read_trace(zn.read(name+'.log').decode(errors='replace'),new_pcs,name)
            need(len(a['jobs'])==len(b['jobs']),
                 name+' inconsistent job count')
            pairs=[]
            for x,y in zip(a['jobs'],b['jobs']):
                pairs.append({'job':x['job'],
                    'b301_join_late_vs_cpu1_compute_success':
                        x['join_minus_compute_success_global_steps'],
                    'b307_join_late_vs_cpu1_compute_success':
                        y['join_minus_compute_success_global_steps'],
                    'b301_snapshot_to_join_global_steps':
                        x['snapshot_to_join_global_steps'],
                    'b307_snapshot_to_join_global_steps':
                        y['snapshot_to_join_global_steps'],
                    'b301_cpu1_compute_span_global_steps':
                        x['cpu1_compute_span_global_steps'],
                    'b307_cpu1_compute_span_global_steps':
                        y['cpu1_compute_span_global_steps']})
            cases[name]={'b301':a,'b307':b,'matched_pairs':pairs}
    return cases

def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--b307-zip',type=Path)
    p.add_argument('--prepare-only',action='store_true')
    args=p.parse_args()
    old.SOURCE_PATH=args.b307_zip
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B309_JOIN_TIMING_EMU_',dir=BUILD))
    receipt={'status':'STOP B309: incomplete','guards_pass':False,
             'firmware_generated':False,'flash_approved':False,
             'device_access':False,'hardware_timing_proven':False,
             'physical_crackle_fixed':False,'timer_ticks_measured':False,
             'hardware_deadline_safe_proven':False,
             'emulator_steps_are_calibrated_timing':False}
    try:
        ref_fixture()
        new_fixture()
        old_pcs=native_markers(False)
        new_pcs=native_markers(True)
        receipt.update(reference_app_sha256=old.reference.APP_SHA,
                       candidate_app_sha256=old.APP_SHA,
                       b307_zip_sha256=old.ZIP_SHA,
                       trace_breakpoints=8,
                       reference_markers={k:hex(v) for k,v in old_pcs.items()},
                       candidate_markers={k:hex(v) for k,v in new_pcs.items()},
                       expected_emulator_cases=18)
        if args.prepare_only:
            receipt.update(status='PASS B309 EXACT NATIVE JOIN/COMPUTE PC PREFLIGHT - NO EMULATOR',
                           guards_pass=True)
        else:
            # Existing verified nine-case B286 engine; only *additional*
            # breakpoints change. No native DSP source or target image changes.
            old.harness.TRACE=TRACE
            baseline,bzip,_=old.emulator_pass(ref_fixture,old.reference.APP_SHA,
                int(old.reference.RESULTS['boot_hook'],16),
                'B309_B301_INSTRUMENTED_EMULATOR_REVIEW_ONLY.zip','B309_B301')
            shutil.copyfile(bzip,out/bzip.name)
            candidate,nzip,_=old.emulator_pass(new_fixture,old.APP_SHA,
                int(old.RESULTS['b307_boot_hook'],16),
                'B309_B307_INSTRUMENTED_EMULATOR_REVIEW_ONLY.zip','B309_B307')
            shutil.copyfile(nzip,out/nzip.name)
            old.compare(baseline,candidate)
            old_pc={k:int(v,16) for k,v in baseline['breakpoints'].items()}
            new_pc={k:int(v,16) for k,v in candidate['breakpoints'].items()}
            need(set(old_pc)==set(TRACE)==set(new_pc),
                 'unexpected actual emulator breakpoint list')
            timelines=make_timing_archive(bzip,nzip,old_pc,new_pc)
            (out/'job_timeline_global_steps.json').write_text(
                json.dumps(timelines,indent=2,sort_keys=True)+'\n')
            receipt.update(status='PASS B309 18/18 NATIVE-IMAGE EMULATOR CASES + CPU0 JOIN/CPU1 COMPLETION TRACES - NO FWSC',
                           guards_pass=True,
                           emulator_cases_passed=18,
                           traced_workloads=list(timelines),
                           audio_and_voice_hash_parity=True,
                           total_traced_jobs=sum(len(v['matched_pairs']) for v in timelines.values()),
                           reference_emulator_sha256=sha(bzip.read_bytes()),
                           candidate_emulator_sha256=sha(nzip.read_bytes()))
    except (Exception,SystemExit) as exc:
        receipt['status']='STOP B309: '+type(exc).__name__+': '+str(exc)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    path=out/OUTPUT
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.is_file() and f!=path and f.suffix in ('.json','.txt','.zip','.log'):
                z.write(f,f.name)
    print(receipt['status'])
    print('UPLOAD:',path)
    print('GLOBAL EMULATOR STEPS, NOT DEVICE TIMER TICKS; DO NOT FLASH')
    return 0 if receipt['guards_pass'] else 1

if __name__=='__main__':
    raise SystemExit(run())
