#!/usr/bin/env python3
"""B306 CPU0/CPU1 overlap *source* matrix for the exact installed FM857 renderer.

The production B288/B301 header joins after just ONE FM voice. Explore
2/3/4 voices before the same strict join, without touching transport or timer
guards. Independently recompile the original B288 mock handoff fixture for
each variant and protect DONE, QUIESCENT, DIGEST, FATAL and seven CPU0 voices.

NO JIELI NATIVE, FWSC, USB, FLASH, DEVICE ACCESS OR HARDWARE APPROVAL.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
SOURCE='B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip'
SOURCE_SHA='2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37'
HEADER_SHA='303834b4f34c6d42c81f5767c5e16023371ae0065251e7ed4790cdf4ff664bf7'
B301='B301_FAST_DRUM_FM855_OVERLAY_NATIVE_REVIEW_ONLY.zip'
B301_SHA='72c4d4d6590f2c4f58af4775ddb1a368c83e7e6b4acde0fd5629ebad2b1d60c6'
B301_APP='1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece'
OUTPUT='B306_CPU0_CPU1_OVERLAP_SOURCE_MATRIX_REVIEW_ONLY.zip'
BEFORE='    b250_voice(v[0],o[0]);'
AFTER='for(unsigned i=1u;i<7u;i++)b250_voice(v[i],o[i]);'
KEEP='''        result=link->join(link->ctx,&digest);
        if(result==B250_FATAL)return B250_FATAL;
        if(result==B250_DONE && digest!=b250_output(link->batch))'''
COUNTS=(1,2,3,4)

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()

def need(ok:bool,why:str)->None:
    if not ok:raise ValueError('STOP B306: '+why)

def find(name:str,expected:str,pattern:str)->Path:
    candidates=[BUILD/name,Path.home()/'Downloads'/name]
    candidates+=sorted(BUILD.glob(pattern+'/'+name))
    for path in dict.fromkeys(candidates):
        if path.is_file() and not path.is_symlink() and path.stat().st_size<20_000_000:
            if sha(path.read_bytes())==expected:return path
    raise ValueError('STOP B306: exact SHA-pinned '+name+' is unavailable')

def safe_zip(path:Path)->zipfile.ZipFile:
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names))
         and not any(n.startswith('/') or '..' in n.split('/') for n in names),
         'source ZIP CRC, duplicate member or unsafe path')
    return z

def variant(header:str,voices:int)->str:
    """Source-only *scheduling* change; preserve every safety and DSP branch."""
    need(voices in COUNTS,'unsupported pre-join voice count')
    need(header.count(BEFORE)==1 and header.count(AFTER)==1
         and header.count(KEEP)==1,'original exact B288 join anchors changed')
    need(header.count('b283_note_digest();')==1 and
         header.count('link->retire(link->ctx)')==1 and
         header.count('if(sent<0)return B250_FATAL;')==1,
         'fault, digest or serial fallback guards changed')
    result=header.replace(BEFORE,
        f'    for(unsigned i=0u;i<{voices}u;i++)b250_voice(v[i],o[i]);',1)
    result=result.replace(AFTER,
        f'for(unsigned i={voices}u;i<7u;i++)b250_voice(v[i],o[i]);',1)
    need(result.count('b250_voice(v[i],o[i]);')==2 and
         KEEP in result and result.count('B250_QUIESCENT')==4,
         'disallowed render semantic drift')
    return result

def deadline_model(voices:int,voice_ticks:tuple[int,...],drum_ticks:int)->dict:
    """Synthetic timing ONLY: illustrates the ORIGINAL join's 1ms guard.
    
    The B251 join tests the deadline BEFORE observing a ready ACK.
    Thus scheduling a join too late can retire an already-finished job.
    No CPU0/CPU1 timings are inferred from hardware peak screenshots.
    """
    need(voices in COUNTS and len(voice_ticks)==7 and
         all(isinstance(x,int) and x>=0 for x in voice_ticks) and
         isinstance(drum_ticks,int) and drum_ticks>=0,
         'synthetic deadline model geometry')
    prejoin=sum(voice_ticks[:voices])
    checked=max(prejoin,drum_ticks)
    accepted=(prejoin<24000 and checked<24000 and checked<120000)
    return {
      'synthetic_only':True,'voices_before_join':voices,
      'cpu0_prejoin_ticks':prejoin,
      'cpu1_completion_ticks':drum_ticks,
      'ack_can_be_observed_before_original_guard':accepted,
      'estimated_join_spin_ticks_if_accepted':max(0,drum_ticks-prejoin) if accepted else None,
      'retire_even_if_cpu1_finished_before_join':prejoin>=24000 and drum_ticks<prejoin,
    }

def test_fixture(original:str,voices:int)->str:
    need(original.count('assert(rendered==1u);')==2 and
         original.count('setting==5u?1u:7u')==1 and
         'test(4u,B250_QUIESCENT,1u,1u,1u);' in original and
         'test(5u,B250_FATAL,1u,0u,0u);' in original,
         'B288 independent handoff mock source changed')
    return (original.replace('assert(rendered==1u);',
                f'assert(rendered=={voices}u);')
            .replace('setting==5u?1u:7u',
                f'setting==5u?{voices}u:7u')
            .replace('join before final six',
                f'join after {voices} local voices'))

def run(cmd:list[str],cwd:Path,tag:str)->str:
    try:
        p=subprocess.run(cmd,cwd=cwd,text=True,capture_output=True,timeout=120)
    except Exception as e:raise ValueError('STOP B306: '+tag+' '+str(e)) from e
    content='COMMAND: '+' '.join(map(str,cmd))+'\n'+p.stdout+p.stderr+'\n'
    (cwd/(tag+'.log')).write_text(content)
    need(p.returncode==0,tag+' exit '+str(p.returncode)+'; inspect generated log')
    return content

def source_review(out:Path)->dict:
    with safe_zip(find(SOURCE,SOURCE_SHA,'B288_DRUM_ONLY_NATIVE_*')) as old, \
         safe_zip(find(B301,B301_SHA,'B301_FAST32_OVERLAY_*')) as new:
        for z in (old,new):
            need('b250_render.h' in z.namelist()
                 and 'receipt.json' in z.namelist(),
                 'required exact source/header receipt missing')
        header=old.read('b250_render.h')
        need(sha(header)==HEADER_SHA and new.read('b250_render.h')==header,
             'B288 header does not equal ACTUAL B301/FM857 used header')
        receipt=json.loads(new.read('receipt.json'))
        need(receipt.get('guards_pass') is True and
             receipt.get('rebased_app_sha256')==B301_APP and
             receipt.get('all_nine_calls_exclusively_patched') is True,
             'B301 native filter/auto overlay provenance changed')
        orig=header.decode('utf-8')
        mock=old.read('b288_protocol_host.c').decode('utf-8')
        core=old.read('bboy_msfa_core.h')
        need('JOIN_TICKS' not in orig and
             'result=link->join(link->ctx,&digest);' in orig,
             'unexpected render/handoff protocol')
        cc=shutil.which('cc')
        need(cc is not None,'host C compiler not found')
        report={
          'guards_pass':False,
          'status':'STOP B306: incomplete',
          'exact_b288_source_zip_sha256':SOURCE_SHA,
          'exact_b301_native_zip_sha256':B301_SHA,
          'exact_fm857_program_sha256':B301_APP,
          'actual_fm857_worker_header_sha256':HEADER_SHA,
          'actual_fm857_prejoin_voices':1,
          'cpu0_total_voice_count':7,
          'cpu1_drum_count':16,
          'unchanged_cpu1_job_deadline_ticks':24000,
          'unchanged_cpu1_half_cutoff_ticks':120000,
          'nominal_audio_half_microseconds':5805,
          'tick_hz':24000000,
          'hardware_results':False,
          'native_compiled':False,
          'firmware_generated':False,
          'device_access':False,
          'flash_approved':False,
          'variants':[]
        }
        # Deliberately synthetic: 7*8k FM ticks, one 16k-tick drum
        # job. A 4-voice prejoin reaches 32k ticks and thus violates
        # the original 24k guard even though CPU1 finished at 16k.
        report['synthetic_deadline_scenarios']=[
            deadline_model(n,(8000,)*7,16000) for n in COUNTS]
        need(report['synthetic_deadline_scenarios'][0]['estimated_join_spin_ticks_if_accepted']==8000
             and report['synthetic_deadline_scenarios'][1]['estimated_join_spin_ticks_if_accepted']==0
             and report['synthetic_deadline_scenarios'][3]['retire_even_if_cpu1_finished_before_join'],
             'original 1ms deadline model/control inconsistent')
        for voices in COUNTS:
            dirname=f'CPU0_{voices}_VOICES_BEFORE_JOIN_REVIEW_ONLY'
            vout=out/dirname
            vout.mkdir()
            h=variant(orig,voices)
            t=test_fixture(mock,voices)
            (vout/'b250_render.h').write_text(h)
            (vout/'b288_protocol_host.c').write_text(t)
            (vout/'bboy_msfa_core.h').write_bytes(core)
            flags=['-std=c11','-O2','-Wall','-Wextra','-Werror',
                   '-fsanitize=undefined','-fno-sanitize-recover=all']
            run([cc,*flags,'-I',str(vout),
                 str(vout/'b288_protocol_host.c'),'-o',
                 str(vout/'b306_host')],vout,'host_compile')
            host_log=run([str(vout/'b306_host')],vout,'host_run')
            (vout/'b306_host').unlink()
            need('PASS B288 host handoff' in host_log,
                 'independent B288 5-case mock not passed '+str(voices))
            report['variants'].append({
                'cpu0_voices_before_join':voices,
                'cpu0_voices_after_join':7-voices,
                'header_sha256':sha(h.encode()),
                'host_fixture_sha256':sha(t.encode()),
                'mock_cases':[
                    'CPU1_DONE_DIGEST_MATCH','CPU1_QUIESCENT_SERIAL',
                    'NO_JOB_SERIAL','DIGEST_MISMATCH_RETIRE',
                    'CPU1_FATAL_STOP'],
                'all_five_host_mock_cases_pass':True,
                'real_timer_deadline_proven':False,
                'worker_job_timing_measured':False
            })
        # In all four reviewed variants the only render change is the local
        # FM compute ordering relative to the same join; all 7 voice calls,
        # CPU1 digest policy and fallback/retirement remain active.
        report['status']='PASS B306 4/4 SOURCE OVERLAP VARIANTS, 20 HOST HANDOFF CASES - NO FWSC'
        report['guards_pass']=True
        return report

def main()->int:
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B306_CPU_OVERLAP_',dir=BUILD))
    receipt={'guards_pass':False,'status':'STOP B306 not started',
             'flash_approved':False,'firmware_generated':False,
             'device_access':False}
    try:receipt=source_review(out)
    except Exception as e:
        receipt['status']='STOP B306: '+type(e).__name__+': '+str(e)
        (out/'traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    (out/'README_REVIEW_ONLY.txt').write_text(
       'B306 source-only CPU0/CPU1 overlap matrix for exact B301/FM857.\n'
       'Full FM857 uses join after ONE CPU0 FM voice; variants 2/3/4 are\n'
       'PROPOSALS for native/real-deadline experiments, NOT firmware.\n'
       'Moving join later can trigger the unchanged 1ms worker deadline even\n'
       'when CPU1 finished early: do not ship without instrumented real timing.\n'
       'Do not turn off FM voices, 16 drum pads, filters, hash, retirement,\n'
       'worker timeout, 5ms half-window cutoff or save/flash protection.\n'
       'NO FWSC, NO DEVICE ACCESS, NEVER FLASH THESE SOURCE FILES.\n')
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file() and p!=dest:z.write(p,p.relative_to(out).as_posix())
    with zipfile.ZipFile(dest) as z:
        need(z.testzip() is None,'generated ZIP CRC error')
    print(receipt['status'])
    print('UPLOAD:',dest)
    print('SOURCE AND HOST ONLY / NO FIRMWARE / DO NOT FLASH')
    return 0 if receipt.get('guards_pass') else 1

if __name__=='__main__':
    raise SystemExit(main())
