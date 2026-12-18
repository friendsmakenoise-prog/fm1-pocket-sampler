#!/usr/bin/env python3
"""B300: host-verified fast drum DSP, then exact native linker review.

Generates no .fwsc and does NOT flash, connect or alter an FM-1. Recompiles
the previously verified B288 CPU0 synth/CPU1 drum program with ONLY four
bounded/bit-exact arithmetic rewrites in each drum loop; all other objects,
CPU1 deadline guards, crash counters, flash handling and sound layout stay.
"""
from __future__ import annotations
import argparse
import json
import hashlib
import shutil
import subprocess
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta300_fast_drum_arithmetic as fast

BUILD=ROOT/'hardware/ac791n/build'
B288='B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip'
B288_SHA='2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37'
B288_ELF_SHA='c7098ca626d109dcb8fd14271f585cd5d6198f60b085a0a45a340e717f21acd5'
OUT='B300_FAST32_CPU0_CPU1_DRUM_NATIVE_REVIEW_ONLY.zip'
RAM_TOP=0x01c20000
RESERVE=3072
BASE_FILES=('crt0.o','bboy_msfa_core.o','b237_state.o','entry.o',
            'hold.o','transport.o','remote.o','guard.o',
            'B252_review.ld','b250_render.h','b251_transport.c','b251_entry.S')

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError('STOP B300: '+msg)

def locate()->Path:
    candidates=[BUILD/B288,Path.home()/'Downloads'/B288]
    candidates+=sorted(BUILD.glob('B288_DRUM_ONLY_NATIVE_*/'+B288))
    for path in dict.fromkeys(candidates):
        if path.is_file() and not path.is_symlink() and sha(path.read_bytes())==B288_SHA:
            return path
    raise ValueError('STOP B300: exact B288 source review ZIP absent or SHA drift')

def command(args:list[str|Path],log:Path,timeout:int=240)->str:
    p=subprocess.run([str(a) for a in args],cwd=ROOT,
        text=True,capture_output=True,timeout=timeout)
    message=p.stdout+'\n'+p.stderr
    log.write_text(message)
    need(p.returncode==0,log.name+' failed '+message[-700:])
    return message

def review(source_only:bool,out:Path)->dict:
    pinned=locate()
    with zipfile.ZipFile(pinned) as z:
        members=z.namelist()
        need(z.testzip() is None and len(members)==len(set(members)),
             'B288 ZIP member CRC / duplicate path')
        receipt=json.loads(z.read('receipt.json'))
        need(receipt.get('guards_pass') is True and
             receipt.get('native_full_link_elf_sha256')==B288_ELF_SHA and
             receipt.get('native_static_free_ram')==5876 and
             receipt.get('candidate_drums_only_batch_bytes')==256,
             'pinned B288 acceptance mismatch')
        need(sha(z.read('B288_DRUM_ONLY_FULL_NATIVE_REVIEW_ONLY.elf'))==B288_ELF_SHA,
             'B288 exact native ELF SHA')
        for name in BASE_FILES:
            need(name in members,'missing B288 native dependency '+name)
            (out/name).write_bytes(z.read(name))
        old=z.read('main_b288.c').decode()
        host_old=z.read('b275_host.c').decode()
        original_tr=sha(z.read('b251_transport.c'))
        original_header=sha(z.read('b250_render.h'))
    new=fast.transform(old)
    host=fast.host_test(host_old)
    (out/'main_b300.c').write_text(new)
    (out/'b300_host_equivalence.c').write_text(host)
    cc=shutil.which('cc')
    need(bool(cc),'host C compiler missing')
    flags=['-std=c11','-O2','-Wall','-Wextra','-Werror',
           '-fsanitize=undefined','-fno-sanitize-recover=all']
    command([cc,*flags,out/'b300_host_equivalence.c','-o',out/'b300_host'],
            out/'host_compile.log')
    result=command([out/'b300_host'],out/'host_equivalence.log')
    need('PASS 1280000 output samples, 20000 randomized blocks, 2858 quiet fallbacks' in result,
         'host DSP bit parity or fallback count')
    (out/'b300_host').unlink()
    report={
      'status':'PASS B300 BIT-EXACT HOST - NATIVE LINK NOT RUN',
      'guards_pass':True,'flash_approved':False,'firmware_generated':False,
      'device_access':False,'hardware_timing_proven':False,
      'physical_crackle_fixed':False,
      'native_compiled':False,'source_parent':'B288 exact accepted native image',
      'source_archive_sha256':B288_SHA,'source_main_sha256':fast.MAIN_SHA,
      'optimized_main_sha256':sha(new.encode()),
      'native_input_transport_sha256':original_tr,
      'native_input_render_header_sha256':original_header,
      'host_equivalence_sha256':sha(host.encode()),
      'host_exact_samples':1_280_000,
      'host_randomized_64_frame_cases':20_000,'host_quiet_fallbacks':2858,
      'updated_drum_sample_loops':2,'bit_exact_operations_per_loop':4,
      'unchanged_FM_voice_count':7,'unchanged_drum_pad_count':16,
      'cpu1_timeout_guards_unchanged':True,'save_journal_unchanged':True,
      'cpu1_snapshots_and_digests_unchanged':True
    }
    if source_only:return report
    sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
    import build_beta01 as tc
    from beta253_lifecycle_emulator import build_tool,sections,sym
    source=BUILD/'beta242_fm846_filter_characters_review/source-d3d2bc975f7cae8e127094019ee71abbe6695579aa670e7d4c0b7d15321d295c'
    dirs=[ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/hal',
          ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/src',
          BUILD/'beta43_src',ROOT/'hardware/ac791n/project',source,out]
    need(all(p.is_dir() for p in dirs),'B288 native include directories unavailable')
    includes=['-I'+str(p.relative_to(ROOT)) for p in dirs]
    flags_native=['-std=c11','-Os','-ffunction-sections','-fno-builtin',
                  '-Wall','-Wno-unused-function']
    build_tool(tc,out,'cc',*flags_native,*includes,
        '-DB250_REVIEW_PARALLEL','-DB275_REVIEW_DRUM',
        '-c',out/'main_b300.c','-o',out/'main.o')
    objects=[out/name for name in ('crt0.o','main.o','bboy_msfa_core.o',
       'b237_state.o','entry.o','hold.o','transport.o','remote.o','guard.o')]
    need(all(p.is_file() for p in objects),'native prerequisite object missing')
    elf=out/'B300_FAST32_FULL_NATIVE_REVIEW_ONLY.elf'
    build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b251_start_review',
               '-T',out/'B252_review.ld',*objects,'-o',elf)
    raw=elf.read_bytes()
    symtxt=tc.tc('common/bin/objdump','-t',elf)
    dis=tc.tc('common/bin/objdump','-d','-j','.text',elf)
    (out/'symbols.txt').write_text(symtxt)
    (out/'text_disassembly.txt').write_text(dis)
    (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',elf))
    section=sections(raw)
    end=sym(symtxt,'_bss_end')
    free=RAM_TOP-end
    need(free>=RESERVE and free>=5876,'static SRAM regressed below B288 acceptance')
    need(len(section.get('.text',b''))<0x50000,'native XIP code size exceeded')
    need(not any(section.get(x,b'') for x in ('.sdata','.sbss','.forbidden')),
         'unexpected native data sections')
    for name in ('b251_batch','b251_compute','b251_idle','b251_start_review',
         'b251_quiet','b275_worker','b275_snapshot','b275_input_digest',
         'b275_output_digest','b283_note_digest','bb_fm_render'):
        need(sym(symtxt,name)>0,'native symbol lost '+name)
    need(sym(symtxt,'b228_stack_top')-sym(symtxt,'b228_stack')==3072,
         'CPU1 stack changed')
    need(sym(symtxt,'b251_batch')==sym(symtxt,'b228_stack_top'),
         'CPU1 batch moved')
    need(sym(symtxt,'b251_batch')+256<=end,
         'CPU1 drum scratch outside retained BSS')
    need('b275_worker' in dis and 'b251_compute' in dis,
         'native drum worker absent from actual code')
    report.update(
        status='PASS B300 BIT-EXACT CPU0/CPU1 FAST DRUM NATIVE REVIEW - NO FWSC',
        native_compiled=True,native_elf_sha256=sha(raw),
        native_static_free_ram=free,native_ram_margin=free-RESERVE,
        native_bss_end=hex(end),native_xip_text_bytes=len(section.get('.text',b'')),
        native_cpu1_stack_bytes=3072,
        native_drum_batch_bytes=256
    )
    return report

def main()->int:
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--source-only',action='store_true')
    args=a.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B300_FAST32_NATIVE_',dir=BUILD))
    receipt={'status':'STOP B300','guards_pass':False,'firmware_generated':False,
             'flash_approved':False,'device_access':False}
    try:receipt=review(args.source_only,out)
    except Exception as e:
        receipt['status']='STOP B300: '+type(e).__name__+': '+str(e)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    dest=out/OUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(out.iterdir()):
            if (f.is_file() and f!=dest and
                f.suffix in ('.c','.S','.h','.o','.elf','.ld','.txt','.log','.json')):
                z.write(f,f.name)
    with zipfile.ZipFile(dest) as z:
        need(z.testzip() is None,'generated review ZIP CRC')
    print(receipt['status'])
    print('UPLOAD:',dest)
    print('NO FWSC PRODUCED / DO NOT FLASH')
    return 0 if receipt.get('guards_pass') else 1

if __name__=='__main__':raise SystemExit(main())
