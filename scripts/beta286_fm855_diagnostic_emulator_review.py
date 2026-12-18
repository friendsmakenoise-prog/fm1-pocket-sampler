#!/usr/bin/env python3
"""B286: exercise actual B285 diagnostic application on the pinned 2-core emulator.

OFFLINE / REVIEW ONLY. No FWSC, firmware packaging, MIDI/USB or flash.
Reuses the exact B278 emulator harness, replacing its FM855 program with
B285's SHA-pinned native application and B284's authentic linked symbols.
Adds synthetic drum retrigger and digest-fault cases to the four B278 baselines.
This is NOT a simulation of the physical pad scanner, and timing is uncalibrated.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta278_fm855_core_drum_emulator as old

BUILD=ROOT/'hardware/ac791n/build'
B284_NAME='B284_CPU1_RETIREMENT_NATIVE_BASE_REVIEW_ONLY.zip'
B284_SHA='d9c969f871c5f5961bd5d608a5eced28c8b9e41b03bca3db0ee0ba774a0ba858'
B284_ELF_SHA='e4fa405da38b7e8447115885cdd97fccc9526c3902c9026ab0a91129b82a3b40'
B285_NAME='B285_FM855_RETIREMENT_OVERLAY_NATIVE_REVIEW_ONLY.zip'
B285_SHA='6b7441ad14192aee239932a795524a4ca3a43d2967a2c5c19964a21ce85b48f2'
B285_APP_SHA='758bba7c20d2eae78bd98befef2d26ee563e44204128fd6b4276abd1774d5ddc'
B285_BASE_SHA='8d71af79a015d3f52c37dfdf9cb1a861e31e7a076d00492edd9c5c2fc93e60d4'
APP=0x02000120
HOOK=0x0201d05c
BASE=0x02000000
OVERLAY=0x02040000
REPORT=0x01c1f2a0
SIZE=203964
OUTNAME='B286_FM855_PAD_RETIREMENT_EMULATOR_EVIDENCE_REVIEW_ONLY.zip'
# Allow B289 to reuse this exact emulator engine against a different pinned
# native parent; default B286 archive provenance remains unchanged.
REPORT_INPUTS={'b285_zip_sha256':B285_SHA,'b284_zip_sha256':B284_SHA}
PASS_STATUS='PASS B286 9/9 EMULATOR AUDIO/STATE/RETRIGGER/DIAGNOSTIC - REVIEW ONLY'
CASES=((0,'serial_4'),(1,'parallel_4'),(5,'serial_16'),(6,'parallel_16'),
       (8,'serial_4_retrigger'),(9,'parallel_4_retrigger'),
       (10,'serial_16_retrigger'),(11,'parallel_16_retrigger'),
       (2,'parallel_digest_fault'))
TRACE=('b253_run','bb_fm_render','b251_compute','b275_worker','b275_snapshot',
       'b283_note_digest','b250_audio_fault')
FIELDS=tuple(old.FIELDS)+('first_failure',)

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def need(ok,msg):
    if not ok:raise ValueError('STOP B286: '+msg)

def locate(name,expected):
    # Reuse the Mac's pinned B284 and B285 build output; do not accept lookalikes.
    candidates=[
        BUILD/name, ROOT/'scripts/b276'/name, Path.home()/'Downloads'/name,
    ]
    candidates+=list(BUILD.glob('B275_DRUM_NATIVE_*/'+name))
    candidates+=list(BUILD.glob('B276_FM854_DRUM_*/'+name))
    candidates+=list(BUILD.glob('B284_*/'+name))
    for p in dict.fromkeys(candidates):
        if p.is_file() and not p.is_symlink() and sha(p.read_bytes())==expected:
            return p
    raise ValueError('STOP B286: exact pinned prerequisite missing: '+name+
                     ' (no similarly named substitutions allowed)')

def input_fixture():
    p284=locate(B284_NAME,B284_SHA)
    p285=locate(B285_NAME,B285_SHA)
    with zipfile.ZipFile(p284) as n, zipfile.ZipFile(p285) as z:
        for archive in (n,z):
            need(archive.testzip() is None and len(archive.namelist())==len(set(archive.namelist())),
                 'review ZIP integrity')
        r284=json.loads(n.read('receipt.json'))
        r285=json.loads(z.read('receipt.json'))
        need(r284.get('guards_pass') is True and r284.get('firmware_generated') is False,
             'B284 base review acceptance')
        need(r285.get('guards_pass') is True and r285.get('firmware_generated') is False,
             'B285 overlay review acceptance')
        elf=n.read('B275_FULL_NATIVE_REVIEW_ONLY.elf')
        need(sha(elf)==B284_ELF_SHA,'exact B284 native ELF')
        sy=n.read('symbols.txt').decode()
        need(old.sy(sy,'_bss_end')==0x01c1f29c,'static RAM BSS end')
        app=z.read('B276_REBASED_APP_BINARY_REVIEW_ONLY_DO_NOT_FLASH.bin')
        base=z.read('B275_parent_app_load.bin')
        need(len(app)==SIZE and sha(app)==B285_APP_SHA,'B285 application content')
        need(sha(base)==B285_BASE_SHA,'B285 B284 native base')
        need(app.count(b'FM-1_994')==2 and b'FM-1_855' not in app,
             'expected emulator-only placeholder identity')
        need(r285['rebased_app_sha256']==B285_APP_SHA and
             r285['preflight_full_link_elf_sha256']==B284_ELF_SHA and
             r285['all_nine_calls_exclusively_patched'] is True and
             r285['static_ram_free']==3428,'B285 native trace and RAM provenance')
        changes=r285['hook_changes']
        need(len(changes)==9 and len({int(h['address'],16) for h in changes})==9,
             'exactly nine unique hook sites')
        allowed={int(h['address'],16)-APP+i for h in changes for i in range(4)}
        need(all(i in allowed or a==b for i,(a,b) in enumerate(zip(base,app))),
             'non-hook B284 app bytes changed')
        for h in changes:
            pc=int(h['address'],16);dst=int(h['destination'],16);off=pc-APP
            need(base[off:off+4].hex()==h['before'] and
                 app[off:off+4]==old.call(pc,dst),'hook instructions changed')
        symbols={name:old.sy(sy,name) for name in old.ALIASES}
        symbols['b253_report']=REPORT
        pcs={name:old.sy(sy,name) for name in old.TRACE}
        pcs['b283_note_digest']=old.sy(sy,'b283_note_digest')
        pcs['normal_loop']=old.sy(sy,'normal_loop')
        need(pcs['normal_loop']==0x020176c0 and
             pcs['b251_compute']==0x0201e6de and
             pcs['b275_worker']==0x02000772,'B284 worker address drift')
        need(REPORT>=old.sy(sy,'_bss_end') and REPORT+128<=0x01c20000-3072,
             'emulator reporting area would consume reserved RAM')
        need(app[HOOK-APP:HOOK-APP+4]==old.call(HOOK,pcs['normal_loop']),
             'original normal-loop call shape changed')
        headers={name:n.read(name) for name in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h')}
    image=bytearray(b'\xff'*(OVERLAY-BASE))
    image[APP-BASE:APP-BASE+len(app)]=app
    return image,headers,symbols,pcs

def retrigger_source()->bytes:
    # B278 R3 already source-pins the real B253 harness and knows exact
    # four/16-drum setup. Add retriggers to *detached DSP state*, not hardware
    # pad scanning; this exercises the actual pending/retrigger renderer.
    s=old.enhanced_source().decode()
    a='(b253_case==5u || b253_case==6u)?16u:4u'
    b='(b253_case==5u || b253_case==6u || b253_case==10u || b253_case==11u)?16u:4u'
    need(s.count(a)==1,'16-drum-case anchor')
    s=s.replace(a,b,1)
    x='b253_case!=5u'
    need(s.count(x)==2,'serial selection plus stack canary anchors')
    s=s.replace(x,'b253_case!=5u && b253_case!=8u && b253_case!=10u')
    # B278 injects b278_set_drums() before B253's later b253_case
    # definition. Its R1 retrigger cases access that symbol in the early
    # helper, so provide a type-identical forward declaration *before* it.
    # No emulator DSP or target firmware code is changed by this declaration.
    decl='static void b278_set_drums(unsigned n){'
    need(s.count(decl)==1,'drum helper declaration anchor')
    s=s.replace(decl,'extern const volatile uint32_t b253_case;\n'+decl,1)
    x='  Q[21]=n;'
    need(s.count(x)==1,'drum fixture final anchor')
    s=s.replace(x,'''  if(b253_case==8u || b253_case==9u ||
     b253_case==10u || b253_case==11u){
     /* Two non-destructive synthetic pad retriggers at the render edge.
      * The real sample loop applies the pending/retrigger fade. */
     for(unsigned i=0;i<n;i++)if(i==0u || i==n-1u){
       bb_sample_voice[i].pending=1u;
       bb_sample_voice[i].retrigger_rem=i==0u?1u:16u;
       bb_sample_voice[i].pending_step_q16=98304u;
       bb52_pad_pending_velocity[i]=90u;
     }
  }
  Q[21]=n;''',1)
    x='Q[18]=b250_get_link()==0;'
    need(s.count(x)==1,'diagnostic output latch anchor')
    s=s.replace(x,x+'Q[22]=b228_mb.pad0[6];',1)
    need('Q[22]=b228_mb.pad0[6];' in s and
         'bb_sample_voice[i].retrigger_rem=i==0u?1u:16u' in s,
         'fault/retrigger instrumentation absent')
    return s.encode()

def parse(log:str,pcs:dict[str,int],mode:int)->dict:
    words={}
    for address,body in re.findall(
        r'^\s*(0x[0-9a-fA-F]+): ((?:[0-9a-fA-F]{8} ?)+)$',log,re.M):
        for i,w in enumerate(body.split()):words[int(address,16)+4*i]=int(w,16)
    q={name:words.get(REPORT+4*i) for i,name in enumerate(FIELDS)}
    hits=[(int(c),int(address,16)) for c,address in
          re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M)]
    seen={name:[cpu for cpu,pc in hits if pc==value] for name,value in pcs.items()}
    parallel=mode in (1,6,9,11)
    serial=mode in (0,5,8,10)
    fault=mode==2
    sixteen=mode in (5,6,10,11)
    base=(q['magic']==0xb253d00d and q['phase']==5 and q['mode']==mode
          and q['active']==7 and q['stop_audio']==0 and q['link_disabled']==1
          and q['held']==1 and q['canary']==1 and (q['nonzero'] or 0)>0
          and q['drum_voices']==(16 if sixteen else 4)
          and seen.get('bb_fm_render')==[0]
          and not seen.get('b250_audio_fault'))
    if serial:
        case_pass=(base and q['started']==0 and q['joins']==0
                   and q['seq']==q['ack']==0 and q['first_failure']==0
                   and not seen.get('b275_worker'))
    elif parallel:
        case_pass=(base and q['started']==1 and q['joins']==4
                   and q['seq']==q['ack']==4 and q['first_failure']==0
                   and seen.get('b251_compute')==[1,1,1,1]
                   and seen.get('b275_worker')==[1,1,1,1]
                   and seen.get('b275_snapshot')==[0,0,0,0]
                   and not seen.get('b283_note_digest'))
    elif fault:
        case_pass=(base and q['started']==1 and q['first_failure']==6
                   and q['joins']>=1 and q['retired']==1
                   and seen.get('b283_note_digest')==[0]
                   and len(seen.get('b275_worker',[]))>=1
                   and all(cpu==1 for cpu in seen.get('b275_worker',[])))
    else:case_pass=False
    return {'case_pass':bool(case_pass),'words':q,'breakpoint_hits':seen,
            'breakpoint_events':len(hits),'mode':mode}

def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepare-only',action='store_true',
                   help='Check all source/package pins without starting emulator')
    args=p.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B286_FM855_DIAG_EMU_',dir=BUILD))
    report={'status':'START','guards_pass':False,'flash_approved':False,
            'device_access':False,'firmware_generated':False,'hardware_timing_proven':False,
            'cases':[], **REPORT_INPUTS}
    try:
        image,headers,aliases,pcs=input_fixture()
        source=retrigger_source()
        report['fixture_guards_pass']=True
        report['emulator_source_sha256']=sha(source)
        report['program_app_sha256']=B285_APP_SHA
        report['tested_cases']=[name for _,name in CASES]
        if args.prepare_only:
            report['status']='PASS B286 SOURCE/IMAGE PREFLIGHT ONLY - EMULATOR NOT RUN'
        else:
            from beta245_emulator_review import emulator,clean_env
            sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
            import build_beta01 as tc
            with tempfile.TemporaryDirectory(prefix='b286-emulator-',dir=BUILD) as t:
                work=Path(t)
                for name,data in headers.items():(work/name).write_bytes(data)
                (work/'b286_overlay.c').write_bytes(source)
                runtime=ROOT/'scripts/b253_overlay_runtime.c'
                need(sha(runtime.read_bytes())==old.B253_RT_SHA,'emulator-only runtime pin')
                (work/'runtime.c').write_bytes(runtime.read_bytes())
                ld=work/'overlay.ld'
                ld.write_text('\n'.join(f'{n} = 0x{v:08x};'
                                        for n,v in aliases.items())+'''
ENTRY(b253_run)
SECTIONS {
 .text 0x02040000 : { KEEP(*(.text.b253_run)) *(.text*) *(.rodata*) . = ALIGN(4); }
 .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }
 /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.forbidden) == 0, "overlay must not allocate static RAM")
''')
                flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections',
                       '-fno-builtin','-Wall']
                obj=work/'b286.o'
                rt=work/'runtime.o'
                elf=work/'b286.elf'
                old.tool_call(tc,out,'cc',*flags,'-I'+str(work.relative_to(ROOT)),
                              '-c',work/'b286_overlay.c','-o',obj)
                old.tool_call(tc,out,'cc',*flags,'-ffreestanding',
                              '-c',work/'runtime.c','-o',rt)
                old.tool_call(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b253_run',
                              '-T',ld,obj,rt,'-o',elf)
                symtext=tc.tc('common/bin/objdump','-t',elf)
                (out/'overlay_symbols.txt').write_text(symtext)
                (out/'overlay_disassembly.txt').write_text(
                    tc.tc('common/bin/objdump','-d','-j','.text',elf))
                pcs['b253_run']=old.sy(symtext,'b253_run')
                pcs['b253_done']=old.sy(symtext,'b253_done')
                code=old.sections(elf.read_bytes())['.text']
                need(0<len(code)<=16384,'emulator test overlay exceeds program budget')
                case_at=old.sy(symtext,'b253_case')-OVERLAY
                need(0<=case_at<=len(code)-4 and case_at%4==0 and
                     code[case_at:case_at+4]==b'\0'*4,
                     'emulator case marker missing/unaligned')
                image[HOOK-BASE:HOOK-BASE+4]=old.call(HOOK,pcs['b253_run'])
                chosen={n:pcs[n] for n in TRACE}
                need(len(set(chosen.values()))==len(chosen),'breakpoint alias collision')
                report['breakpoints']=dict((k,hex(v)) for k,v in chosen.items())
                binary,report['emulator']=emulator(work,BUILD/'b245_emulator_cache')
                passed={}
                for mode,name in CASES:
                    case_dir=work/name
                    case_dir.mkdir()
                    (case_dir/'work').mkdir()
                    data=bytearray(code)
                    struct.pack_into('<I',data,case_at,mode)
                    fp=case_dir/'emulator-only.xip'
                    fp.write_bytes(bytes(image)+data)
                    env=clean_env()
                    env['FM1_BREAK_PCS']=','.join(hex(pcs[n]) for n in TRACE)
                    env['FM1_DUAL_TRACE']='1'
                    cmd=[str(binary),'--bin',str(fp),'--entry',hex(APP),
                         '--steps',str(old.STEP_BUDGET),'--dump',hex(REPORT),'32']
                    log=out/(name+'.log')
                    print('EMULATOR',name,flush=True)
                    with log.open('wb') as f:
                        try:
                            rc=subprocess.run(cmd,cwd=case_dir,env=env,stdout=f,
                                stderr=subprocess.STDOUT,
                                timeout=old.CASE_TIMEOUT_SECONDS).returncode
                        except subprocess.TimeoutExpired:rc='timeout'
                    entry=parse(log.read_text(errors='replace'),pcs,mode)
                    entry.update(name=name,returncode=rc,log_sha256=sha(log.read_bytes()),
                                 trace_budget_exhausted=entry['breakpoint_events']>=64)
                    report['cases'].append(entry)
                    fp.unlink()
                    need(rc==0 and not entry['trace_budget_exhausted']
                         and entry['case_pass'],name+' emulator failed, see raw log')
                    passed[name]=entry
                    if name in ('parallel_4','parallel_16',
                                'parallel_4_retrigger','parallel_16_retrigger'):
                        base=passed[name.replace('parallel_','serial_')]
                        for field in ('audio_hash','voice_hash','drum_voice_hash',
                                      'drum_gain_hash','nonzero'):
                            need(entry['words'][field]==base['words'][field],
                                 name+' output/state changed: '+field)
                    if mode==2:
                        base=passed['serial_4']
                        for field in ('audio_hash','voice_hash','drum_voice_hash',
                                      'drum_gain_hash','nonzero'):
                            need(entry['words'][field]==base['words'][field],
                                 'digest failure does not revert to serial '+field)
                report.update(status=PASS_STATUS,
                              guards_pass=True,emulator_cases_passed=len(CASES))
    except (Exception,SystemExit) as e:
        import traceback
        report['status']='STOP B286: '+type(e).__name__+': '+str(e)
        (out/'python_exception.log').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    dest=out/OUTNAME
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.is_file() and f.suffix in ('.json','.log','.txt','.ld'):
                z.write(f,f.name)
    print(report['status'])
    print('UPLOAD:',dest)
    print('NO FWSC / NO PHYSICAL HARDWARE TEST / DO NOT FLASH')
    return 0 if not report['status'].startswith('STOP') else 1

if __name__=='__main__':
    raise SystemExit(run())
