#!/usr/bin/env python3
"""B312: exact B307 transport-ABI-safe CPU0 readiness source review.

B311 host prototype passed its 57 cases but appended callback fields to
b250_link. The exact B307 linked transport.o owns only a 0x14-byte bss link,
so it MUST NOT be paired with B311's larger structure. B312 derives an
externally probed renderer directly from the exact B307 header, preserves
the original link ABI and fail-closes without a native measured WCET.

Host C and 16 synthetic deadline scenarios ONLY. No Jieli native binary,
physical TIMER samples, firmware update, USB, MIDI or flash approval.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
SOURCE=ROOT/'hardware/ac791n/review/b312/b312_probe.h'
OUTPUT='B312_ABI_SAFE_CPU1_READINESS_SOURCE_REVIEW_ONLY.zip'
B307='B307_CPU0_TWO_VOICE_OVERLAP_NATIVE_REVIEW_ONLY.zip'
B307_SHA='70f41acfecb05fc0853e1344d8231a93357387614e5a2654ff1bb11b192ddb98'
HEADER_SHA='fe407bb019b196659e04a11abb43c119a8d770c8f1649e97724cffe5af6718e4'
B310='B310_CPU1_ACK_CPU0_GUARDED_JOIN_EMULATOR_REVIEW_ONLY.zip'
B310_SHA='57a14085d680963d0b0509757d478ed6975a06e7710ed6e898c5d78e923ad52e'
B311='B311_BUDGETED_NONBLOCKING_OVERLAP_SOURCE_REVIEW_ONLY.zip'
B311_SHA='b7fab917f4d6dc6947d6952c1ff664d314868e5599d02d430048ba6a4a993c57'
LOOP_PRE='    for(unsigned i=0u;i<2u;i++)b250_voice(v[i],o[i]);'
LOOP_POST='for(unsigned i=2u;i<7u;i++)b250_voice(v[i],o[i]);'
GATE='''    b250_voice(v[0],o[0]);
    unsigned b312_prejoin=1u;
    /* Kept OUTSIDE b250_link: the native transport.o owns only 20 bytes. */
    if(sent && b312_probe_pending()==1){
        b250_voice(v[1],o[1]);
        b312_prejoin=2u;
    }'''
END='for(unsigned i=b312_prejoin;i<7u;i++)b250_voice(v[i],o[i]);'
DECL='''/* The eventual read-only implementation MUST live in a safely rebuilt
 * transport object and may only return 1 after measured worst-case timing.
 * The current review has NO target implementation or calibrated WCET. */
extern int b312_probe_pending(void);
'''
OLD_TYPE='''typedef struct { void *ctx; b250_batch *batch;
 int (*submit)(void *,uint32_t); int (*join)(void *,uint32_t *);
 int (*retire)(void *); } b250_link;'''
HOST_B311_START='static int allow_extra(void *ctx,uint32_t wcet){'
HOST_B311_END='static int join(void *ctx,uint32_t *digest){'
HOST_PROBE='''int b312_probe_pending(void){
    ++allow_calls;
    assert(rendered==1u);
    /* Every value is hypothetical host input, NEVER target measurement. */
    b312_probe_view v={0};
    v.now=1000u;v.job_start=0u;v.half_start=0u;
    v.sequence=1u;v.published_sequence=1u;
    v.published_sequence_inverse=~1u;
    v.ack=0u;v.bad=0u;v.enabled=1u;v.failed=0u;v.inflight=1u;
    v.next_voice_wcet_ticks=policy==6?0u:4000u;
    v.join_reserve_ticks=1000u;
    if(policy==0)return 0;
    if(policy==2)v.ack=v.sequence;
    if(policy==3)v.now=22000u;
    if(policy==4)v.bad=1u;
    if(policy==5)return -1; /* invalid probe: fail closed */
    assert(policy>=0 && policy<=6);
    return (int)b312_probe_can_add_voice(&v);
}
'''
HOST_BOUND='''static void test_budget_boundaries(void){
    b312_probe_view v={0};
    v.now=1000u;v.job_start=0u;v.half_start=0u;
    v.sequence=1u;v.published_sequence=1u;
    v.published_sequence_inverse=~1u;
    v.ack=0u;v.enabled=1u;v.inflight=1u;
    v.next_voice_wcet_ticks=4000u;v.join_reserve_ticks=1000u;
    assert(b312_probe_can_add_voice(&v)==1u);
    v.now=19000u;assert(b312_probe_can_add_voice(&v)==0u);
    v.now=18999u;assert(b312_probe_can_add_voice(&v)==1u);
    v.half_start=v.now-115000u;assert(b312_probe_can_add_voice(&v)==0u);
    v.half_start=v.now-114999u;assert(b312_probe_can_add_voice(&v)==1u);
    v.half_start=0u;v.now=1000u;
    v.ack=1u;assert(b312_probe_can_add_voice(&v)==0u);v.ack=0u;
    v.bad=1u;assert(b312_probe_can_add_voice(&v)==0u);v.bad=0u;
    v.published_sequence_inverse=0u;
    assert(b312_probe_can_add_voice(&v)==0u);
    v.published_sequence_inverse=~1u;
    v.inflight=0u;assert(b312_probe_can_add_voice(&v)==0u);v.inflight=1u;
    v.enabled=0u;assert(b312_probe_can_add_voice(&v)==0u);v.enabled=1u;
    v.failed=1u;assert(b312_probe_can_add_voice(&v)==0u);v.failed=0u;
    v.next_voice_wcet_ticks=0u;assert(b312_probe_can_add_voice(&v)==0u);
    v.next_voice_wcet_ticks=4000u;v.join_reserve_ticks=0u;
    assert(b312_probe_can_add_voice(&v)==0u);
    v.join_reserve_ticks=0xffffffffu;
    assert(b312_probe_can_add_voice(&v)==0u);
    assert(b312_probe_can_add_voice(0)==0u);
    v.join_reserve_ticks=1000u;
    /* Wraparound before either 24k/120k period expires is supported. */
    v.now=12u;v.job_start=0xfffffff0u;v.half_start=0xfffffff0u;
    assert(b312_probe_can_add_voice(&v)==1u);
}
'''
def sha(x:bytes)->str:return hashlib.sha256(x).hexdigest()
def need(ok:bool,why:str):
    if not ok:raise ValueError('STOP B312: '+why)
def single(s:str,a:str,b:str)->str:
    need(s.count(a)==1,'missing or duplicated pinned source anchor: '+a[:70])
    return s.replace(a,b,1)
def locate(name:str,digest:str,explicit:Path|None)->Path:
    roots=[BUILD/name,Path.home()/'Downloads'/name]
    roots+=sorted(BUILD.glob('B3*/'+name))
    roots+=sorted(BUILD.glob('B3*/*/'+name))
    for p in ([explicit] if explicit is not None else roots):
        if p and p.is_file() and not p.is_symlink() and p.stat().st_size<20_000_000:
            if sha(p.read_bytes())==digest:return p
    raise ValueError('STOP B312: missing exact SHA-pinned '+name+'; supply --'+name.split('_')[0].lower()+'-zip')
def safezip(path:Path):
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names)) and not any(
        n.startswith('/') or '..' in n.split('/') for n in names),
        'unsafe ZIP/CRC '+path.name)
    return z
def candidate(b307_header:bytes)->bytes:
    need(sha(b307_header)==HEADER_SHA,'B307 linked header SHA not verified')
    source=b307_header.decode('utf-8')
    need(source.count(OLD_TYPE)==1,'B307 link ABI anchor drifted')
    out=single(source,LOOP_PRE,GATE)
    out=single(out,LOOP_POST,END)
    out=single(out,'static inline int b250_render(',DECL+'static inline int b250_render(')
    need(out.count(OLD_TYPE)==1 and out.count('b312_probe_pending()')==1 and
         out.count('b250_voice(v[0],o[0]);')==1 and
         out.count('b250_voice(v[1],o[1]);')==1 and
         out.count(END)==1,
         'candidate voice order/ABI/probe altered')
    inverse=single(out,DECL+'static inline int b250_render(','static inline int b250_render(')
    inverse=single(inverse,END,LOOP_POST)
    inverse=single(inverse,GATE,LOOP_PRE)
    need(inverse==source,'candidate modified code beyond three exact anchors')
    return out.encode()
def mock(b311_host:bytes)->bytes:
    s=b311_host.decode('utf-8')
    s=single(s,'#include "b311_budget.h"','#include "b312_probe.h"')
    start=s.find(HOST_B311_START);end=s.find(HOST_B311_END,start)
    need(start>=0 and end>start,'missing B311 host probe')
    s=s[:start]+HOST_PROBE+s[end:]
    s=single(s,'    if(p>0)link.b311_allow_extra=allow_extra;\n','')
    s=single(s,'    link.b311_second_voice_wcet_ticks=(p==6?0u:4000u);\n','')
    s=single(s,'assert(allow_calls==((p>0&&p!=6&&sent)?1u:0u));',
                'assert(allow_calls==(sent?1u:0u));')
    start=s.find('static void test_budget_boundaries(void){')
    end=s.find('static void no_link(void){',start)
    need(start>=0 and end>start,'missing B311 boundary tests')
    s=s[:start]+HOST_BOUND+s[end:]
    s=single(s,'PASS B311 %u host handoff cases','PASS B312 %u ABI-safe host handoff cases')
    need('b311_allow_extra' not in s and 'b311_budget_view' not in s,
         'old B311 ABI fields leaked into host mock')
    return s.encode()
def verify_timelines(z:zipfile.ZipFile)->dict:
    r=json.loads(z.read('receipt.json'))
    need(r['guards_pass'] is True and r['emulator_cases_passed']==18 and
         r['matched_ack_jobs']==17 and r['hardware_timing_proven'] is False and
         r['global_emulator_steps_calibrated_to_timer'] is False,
         'B310 receipt mismatched or wrong clock claims')
    timelines=json.loads(z.read('cpu0_join_cpu1_ack_global_steps.json'))
    counts={'total_jobs':0,'four_drum_candidate_ack_before_join':0,
            'sixteen_drum_candidate_join_before_ack':0}
    for name in ('parallel_4','parallel_4_retrigger','parallel_16',
                 'parallel_16_retrigger','parallel_digest_fault'):
        for job in timelines[name]['b307']['jobs']:
            counts['total_jobs']+=1
            if name.startswith('parallel_4') and job['join_minus_ack_store_global_steps']>0:
                counts['four_drum_candidate_ack_before_join']+=1
            if name.startswith('parallel_16') and job['join_minus_ack_store_global_steps']<0:
                counts['sixteen_drum_candidate_join_before_ack']+=1
    need(counts=={'total_jobs':17,'four_drum_candidate_ack_before_join':8,
                 'sixteen_drum_candidate_join_before_ack':8},
         'B310 trace provenance/pattern changed')
    return counts
def host_run(cmd:list[str],cwd:Path,label:str)->str:
    p=subprocess.run(cmd,cwd=cwd,capture_output=True,text=True,timeout=120)
    log='COMMAND: '+' '.join(str(c) for c in cmd)+'\n'+p.stdout+p.stderr+f'\nRETURN: {p.returncode}\n'
    (cwd/(label+'.log')).write_text(log)
    need(p.returncode==0,label+' failed; '+log[-1200:])
    return log
def decision_sim(job:int,half:int,cpu1_done:bool,wcet:int,reserve:int)->bool:
    if job>=24000 or half>=120000 or cpu1_done or wcet<=0 or reserve<=0:return False
    cost=wcet+reserve
    if cost>0xffffffff:return False
    return cost<24000-job and cost<120000-half
def review(out:Path,b307p:Path,b310p:Path,b311p:Path)->dict:
    with safezip(b307p) as z:
        render=z.read('b250_render.h')
        core=z.read('bboy_msfa_core.h')
        symbols=z.read('symbols.txt').decode()
        native_receipt=json.loads(z.read('receipt.json'))
    need(native_receipt['guards_pass'] is True and
         native_receipt['native_compiled'] is True and
         native_receipt['cpu0_voices_before_join']==2 and
         bool(re.search(r'^01c1e8f8\s+l\s+\.bss\s+00000014\s+link\s*$',symbols,re.M)),
         'B307 transport native link must be exactly 20 bytes at 0x01c1e8f8')
    with safezip(b310p) as z:counts=verify_timelines(z)
    with safezip(b311p) as z:
        old_receipt=json.loads(z.read('receipt.json'))
        need(old_receipt['guards_pass'] is True and
             old_receipt['host_mock_cases']==57 and
             old_receipt['b307_original_header_sha256']==HEADER_SHA and
             b'b311_allow_extra' in z.read('b250_render.h'),
             'B311 source/probe ABI risk provenance')
        host=mock(z.read('b311_host.c'))
        sweep=json.loads(z.read('synthetic_budget_sweep.json'))
    b312=candidate(render)
    header=SOURCE.read_bytes()
    need(b'#define B312_JOB_TICKS 24000u' in header and
         b'#define B312_HALF_TICKS 120000u' in header and
         b'!s->next_voice_wcet_ticks' in header and
         b's->published_sequence_inverse!=~s->sequence' in header,
         'B312 guard source changed')
    for name,blob in [('b250_render.h',b312),('bboy_msfa_core.h',core),
                      ('b312_probe.h',header),('b312_host.c',host)]:
        (out/name).write_bytes(blob)
    cc=shutil.which('cc')
    need(cc is not None,'host C compiler unavailable')
    host_run([cc,'-std=c11','-O2','-Wall','-Wextra','-Werror',
              '-fsanitize=undefined','-fno-sanitize-recover=all',
              '-I',str(out),str(out/'b312_host.c'),'-o',
              str(out/'b312_host')],out,'host_compile')
    text=host_run([str(out/'b312_host')],out,'host_run')
    need('PASS B312 57 ABI-safe host handoff cases' in text,
         'B312 host proof missing')
    (out/'b312_host').unlink()
    results=[]
    for x in sweep:
        w=x['voice_wcet_ticks_assumed']
        pending=x['cpu1_pending_after_first_voice']
        allowed=decision_sim(w,w,not pending,w,1000)
        need(allowed==x['second_prejoin_voice_allowed'],
             'B312 budget no longer agrees with prior B311 source model')
        results.append({'synthetic_only':True,'assumed_voice_ticks':w,
                        'assumed_cpu1_drums_ticks':x['cpu1_drum_ticks_assumed'],
                        'allow_second_voice':allowed})
    need(len(results)==16 and sum(x['allow_second_voice'] for x in results)==6,
         'B312 synthetic 16-case sweep drift')
    (out/'synthetic_sweep.json').write_text(json.dumps(results,indent=2)+'\n')
    return {'status':'PASS B312 ABI-SAFE 20-BYTE LINK + 57 HOST HANDOFF CASES + 16 SYNTHETIC BUDGET SCENARIOS - SOURCE ONLY',
            'guards_pass':True,'source_B307_sha256':B307_SHA,
            'source_B310_sha256':B310_SHA,'source_B311_sha256':B311_SHA,
            'b307_original_header_sha256':HEADER_SHA,
            'candidate_header_sha256':sha(b312),
            'native_transport_link_size_bytes':20,
            'native_transport_link_address':'0x01c1e8f8',
            'candidate_link_ABI_identical_to_B307':True,
            'original_24k_worker_120k_half_deadlines_unchanged':True,
            'original_digest_retire_fatal_paths_unchanged':True,
            'host_handoff_cases':57,'synthetic_scenarios':len(results),
            'synthetic_second_voice_allowed':6,
            'b310_trace_summary':counts,
            'native_readiness_callback_implemented':False,
            'measured_wcet_ticks':None,
            'hardware_timer_traces_available':False,
            'physical_signal_clipping_vs_deadline_classified':False,
            'native_compiled':False,'firmware_generated':False,
            'device_access':False,'flash_approved':False}
def main()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('b307','b310','b311'):ap.add_argument('--'+n+'-zip',type=Path)
    args=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B312_ABI_SAFE_REVIEW_',dir=BUILD))
    result={'guards_pass':False,'status':'STOP B312 incomplete','native_compiled':False,
            'firmware_generated':False,'device_access':False,'flash_approved':False}
    try:
        result=review(out,locate(B307,B307_SHA,args.b307_zip),
                      locate(B310,B310_SHA,args.b310_zip),
                      locate(B311,B311_SHA,args.b311_zip))
    except Exception as exc:
        result['status']='STOP B312: '+type(exc).__name__+': '+str(exc)
        (out/'traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    (out/'README_REVIEW_ONLY.txt').write_text(
        'B312: B311 introduced a dangerous transport ABI extension (28 vs 20 bytes).\n'
        'This B307-derived experiment preserves the exact original 20-byte link,\n'
        'moves the second-voice readiness decision to an external function,\n'
        'and refuses to enable two voices without a separately linked, measured,\n'
        'memory-order-correct CPU1 pending + TIMER callback. No such callback\n'
        'exists in this archive; this is only a host scheduling safety model.\n'
        'No target CPU ticks, physical audio evidence, FWSC, or flashing.\n')
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.is_file() and f!=dest and f.suffix in ('.h','.c','.json','.txt','.log'):
                z.write(f,f.name)
    with zipfile.ZipFile(dest) as z:need(z.testzip() is None,'output ZIP CRC')
    print(result['status'])
    print('UPLOAD:',dest)
    print('SOURCE/HOST ONLY; NO FWSC; FM857 UNTOUCHED')
    return 0 if result.get('guards_pass') else 1
if __name__=='__main__':raise SystemExit(main())
