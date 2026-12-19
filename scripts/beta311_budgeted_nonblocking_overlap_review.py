#!/usr/bin/env python3
"""B311: review-only fail-closed one/two-voice overlap scheduling source.

Use the exact B307 native-review header, pin every original DSP/fault path,
and add an OPTIONAL read-only probe after the first CPU0 voice. The second
voice may execute before the original join only with an explicit externally
calibrated WCET and a separately validated budget callback.

The source-only mock uses SYNTHETIC ticks. No native JieLi build, emulator
timing claim, FWSC, USB/device access, or physical release approval.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta308_two_voice_emulator_compare as b308
import beta306_cpu_overlap_source_matrix_review as b306

BUILD=ROOT/'hardware/ac791n/build'
SRC=ROOT/'hardware/ac791n/review/b311'
OUT='B311_BUDGETED_NONBLOCKING_OVERLAP_SOURCE_REVIEW_ONLY.zip'
TYPE_OLD=' int (*retire)(void *); } b250_link;'
TYPE_NEW=''' int (*retire)(void *);
 /* Review-only; absent callback/bound => always join after one voice. */
 int (*b311_allow_extra)(void *,uint32_t);
 uint32_t b311_second_voice_wcet_ticks; } b250_link;'''
BEFORE='    for(unsigned i=0u;i<2u;i++)b250_voice(v[i],o[i]);'
BEFORE_NEW='''    b250_voice(v[0],o[0]);
    unsigned b311_prejoin=1u;
    if(sent && link->b311_allow_extra && link->b311_second_voice_wcet_ticks){
        /* Probe may ONLY approve an extra voice after an independent
         * bounded TIMER/ACK read. It may NOT accept or retire a job. */
        int b311_allowed=link->b311_allow_extra(
            link->ctx,link->b311_second_voice_wcet_ticks);
        if(b311_allowed==1){b250_voice(v[1],o[1]);b311_prejoin=2u;}
    }'''
AFTER='for(unsigned i=2u;i<7u;i++)b250_voice(v[i],o[i]);'
AFTER_NEW='for(unsigned i=b311_prejoin;i<7u;i++)b250_voice(v[i],o[i]);'
RETAIN=(
  'result=link->join(link->ctx,&digest);',
  'if(result==B250_FATAL)return B250_FATAL;',
  'if(result==B250_DONE && digest!=b250_output(link->batch))',
  'b283_note_digest();',
  'if(!link->retire(link->ctx))return B250_FATAL;',
  'if(result!=B250_DONE && result!=B250_QUIESCENT)',
  'return B250_FATAL;',
)

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def need(ok:bool,reason:str):
    if not ok:
        raise ValueError('STOP B311: '+reason)

def replace_one(source:str,old:str,new:str)->str:
    need(source.count(old)==1,'missing or ambiguous pinned B307 anchor '+old[:70])
    return source.replace(old,new,1)

def candidate(source:bytes)->bytes:
    need(sha(source)==b308.HEADER_SHA,
         'exact B307 native renderer header SHA changed')
    source_text=source.decode('utf-8')
    need(source_text.count('b250_voice(v[i],o[i]);')==2,
         'B307 seven-voice call sites drifted')
    for needle in RETAIN:
        need(needle in source_text,'original B307 fault/digest anchor absent: '+needle)
    out=replace_one(source_text,TYPE_OLD,TYPE_NEW)
    out=replace_one(out,BEFORE,BEFORE_NEW)
    out=replace_one(out,AFTER,AFTER_NEW)
    need(out.count('b250_voice(v[0],o[0]);')==1 and
         out.count('b250_voice(v[1],o[1]);')==1 and
         out.count(AFTER_NEW)==1 and
         'if(sent && link->b311_allow_extra && link->b311_second_voice_wcet_ticks)' in out,
         'optional second-voice gate or seven-voice fallback absent')
    for needle in RETAIN:
        need(out.count(needle)==source_text.count(needle),
             'original fault/digest semantics drifted: '+needle)
    # Strong exactness gate: inverse replacement recovers the original file.
    inverse=out.replace(AFTER_NEW,AFTER).replace(BEFORE_NEW,BEFORE).replace(TYPE_NEW,TYPE_OLD)
    need(inverse==source_text,'scheduling transform changed unrelated source')
    return out.encode('utf-8')

def budget_model(job_elapsed:int,half_elapsed:int,wcet:int,reserve:int,
                 pending:bool,invalid:bool=False)->bool:
    vals=(job_elapsed,half_elapsed,wcet,reserve)
    need(all(isinstance(x,int) and 0<=x<=0xffffffff for x in vals),
         'invalid synthetic budget field')
    if invalid or not pending or wcet==0 or reserve==0:
        return False
    if job_elapsed>=24000 or half_elapsed>=120000:
        return False
    total=wcet+reserve
    if total>0xffffffff:
        return False
    return total<24000-job_elapsed and total<120000-half_elapsed

def synthetic_sweep()->list[dict]:
    out=[]
    for wcet in (4000,8000,12000,16000):
        for drums in (2000,9000,16000,23000):
            # Illustrative bounded voice time, AFTER the first CPU0 voice.
            pending=drums>wcet
            allowed=budget_model(wcet,wcet,wcet,1000,pending)
            one=b306.deadline_model(1,(wcet,)*7,drums)
            two=b306.deadline_model(2,(wcet,)*7,drums)
            need(not allowed or two['ack_can_be_observed_before_original_guard'],
                 'budget permitted synthetic late join at original 24k guard')
            out.append({'synthetic_only':True,
                        'voice_wcet_ticks_assumed':wcet,
                        'cpu1_drum_ticks_assumed':drums,
                        'join_reserve_ticks_assumed':1000,
                        'cpu1_pending_after_first_voice':pending,
                        'second_prejoin_voice_allowed':allowed,
                        'selected_prejoin_voices':2 if allowed else 1,
                        'one_voice_model':one,'two_voice_model':two})
    need(len(out)==16 and
         any(x['second_prejoin_voice_allowed'] for x in out) and
         any(not x['second_prejoin_voice_allowed'] for x in out) and
         not any(x['second_prejoin_voice_allowed'] and
                 x['two_voice_model']['retire_even_if_cpu1_finished_before_join']
                 for x in out),
         'synthetic scheduler guard acceptance')
    return out

def run_process(cmd:list[str],workdir:Path,name:str):
    r=subprocess.run(cmd,cwd=workdir,capture_output=True,text=True,timeout=120)
    log='COMMAND: '+' '.join(map(str,cmd))+'\n'+r.stdout+r.stderr+f'\nEXIT: {r.returncode}\n'
    (workdir/(name+'.log')).write_text(log)
    need(r.returncode==0,name+' failed: '+log[-2000:])
    return log

def review(out:Path,b307_zip:Path|None)->dict:
    b308.SOURCE_PATH=b307_zip
    b308.validated_new()  # full native B307 ELF/source/hash/symbol/rebase proofs
    with zipfile.ZipFile(b308.locate()) as z:
        need(z.testzip() is None,'B307 source ZIP CRC')
        header=z.read('b250_render.h')
        core=z.read('bboy_msfa_core.h')
        b307_receipt=json.loads(z.read('receipt.json'))
    need(b307_receipt['guards_pass'] is True and
         b307_receipt['cpu0_voices_before_join']==2 and
         sha(header)==b308.HEADER_SHA,
         'B307 source provenance changed')
    budget=(SRC/'b311_budget.h').read_bytes()
    mock=(SRC/'b311_host.c').read_bytes()
    need(b'#define B311_WORKER_TICKS 24000u' in budget and
         b'#define B311_HALF_TICKS 120000u' in budget and
         b'if(cost>=B311_WORKER_TICKS-v->job_elapsed_ticks' in budget and
         b'if(cost<v->next_voice_wcet_ticks)' in budget and
         b'if(b311_allowed==1)' not in mock and
         b'for(int p=0;p<=6;p++)for(int m=1;m<=8;m++)one(p,m);' in mock,
         'host budget-source safety anchors drifted')
    variant=candidate(header)
    (out/'b250_render.h').write_bytes(variant)
    (out/'bboy_msfa_core.h').write_bytes(core)
    (out/'b311_budget.h').write_bytes(budget)
    (out/'b311_host.c').write_bytes(mock)
    cc=shutil.which('cc')
    need(cc is not None,'host C compiler is unavailable')
    run_process([cc,'-std=c11','-O2','-Wall','-Wextra','-Werror',
                 '-fsanitize=undefined','-fno-sanitize-recover=all',
                 '-I',str(out),str(out/'b311_host.c'),'-o',
                 str(out/'b311_host_bin')],out,'host_compile')
    run_log=run_process([str(out/'b311_host_bin')],out,'host_run')
    need('PASS B311 57 host handoff cases' in run_log,
         'source-host 57-case matrix not confirmed')
    (out/'b311_host_bin').unlink()
    sweep=synthetic_sweep()
    (out/'synthetic_budget_sweep.json').write_text(
        json.dumps(sweep,sort_keys=True,indent=2)+'\n')
    return {
      'status':'PASS B311 57 HOST HANDOFF CASES + 16 SYNTHETIC BUDGET SCENARIOS - SOURCE ONLY',
      'guards_pass':True,
      'b307_native_zip_sha256':b308.ZIP_SHA,
      'b307_original_header_sha256':b308.HEADER_SHA,
      'candidate_header_sha256':sha(variant),
      'candidate_header_exact_source_only_transformation':True,
      'b311_budget_header_sha256':sha(budget),
      'b311_host_mock_sha256':sha(mock),
      'cpu0_voice_count_unchanged':7,
      'cpu1_drum_count_unchanged':16,
      'original_worker_guard_ticks_unchanged':24000,
      'original_half_guard_ticks_unchanged':120000,
      'original_join_digest_retire_fatal_paths_unchanged':True,
      'host_mock_cases':57,
      'synthetic_budget_scenarios':len(sweep),
      'synthetic_two_voice_selected':sum(x['second_prejoin_voice_allowed'] for x in sweep),
      'synthetic_late_join_with_second_voice':sum(
          x['second_prejoin_voice_allowed'] and
          x['two_voice_model']['retire_even_if_cpu1_finished_before_join']
          for x in sweep),
      'unproven_and_unset_second_voice_wc_timing':True,
      'actual_hw_timer_readiness_callback_implemented':False,
      'native_compiled':False,
      'jieli_emulator_executed':False,
      'hardware_timing_proven':False,
      'audible_crackle_fixed':False,
      'firmware_generated':False,
      'device_access':False,
      'flash_approved':False,
    }

def main()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--b307-zip',type=Path)
    args=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B311_NONBLOCKING_BUDGET_',dir=BUILD))
    receipt={'status':'STOP B311: incomplete','guards_pass':False,
             'native_compiled':False,'firmware_generated':False,
             'device_access':False,'flash_approved':False,
             'hardware_timing_proven':False}
    try:
        receipt=review(out,args.b307_zip)
    except (Exception,SystemExit) as exc:
        receipt['status']='STOP B311: '+type(exc).__name__+': '+str(exc)
        (out/'traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    (out/'README_REVIEW_ONLY.txt').write_text(
        'B311 optional second CPU0 FM voice only after one voice and externally\n'
        'validated budget/readiness approval. Without calibrated WCET and\n'
        'native TIMER callback it is DISABLED, conservatively one voice.\n'
        'The C 57-case host mock and Python 16-case model use synthetic input\n'
        'and do not establish target timing, CPU1 ACK visibility or hardware\n'
        'audio quality. Original join, digest, retirement and FATAL kept.\n'
        'NO JIELI EMULATOR, NO NATIVE FIRMWARE BUILD, NO FWSC, NO FLASH.\n')
    target=out/OUT
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if p.is_file() and p!=target and p.suffix in ('.txt','.json','.log','.h','.c'):
                z.write(p,p.name)
    with zipfile.ZipFile(target) as z:
        need(z.testzip() is None,'written review ZIP CRC')
    print(receipt['status'])
    print('UPLOAD:',target)
    print('SOURCE/HOST/SYNTHETIC REVIEW ONLY; NO FWSC, DO NOT FLASH')
    return 0 if receipt.get('guards_pass') else 1

if __name__=='__main__':
    raise SystemExit(main())
