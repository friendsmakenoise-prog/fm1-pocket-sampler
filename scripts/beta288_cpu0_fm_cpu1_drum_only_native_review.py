#!/usr/bin/env python3
"""B288: native CPU0 FM/Bass + CPU1 drums-only source/link experiment.

Builds an authentic JieLi PI32v2 ELF from the EXACT B254 FM846 source plus
the verified B275+B283 R1 diagnostic integration. Unlike B284, recompiles
the B251 entry assembler so the shared FM batch is removed (256B drum bus).
Review-only: NO flashable firmware, no overlay rebase or physical timing claim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta275_core_drum_review as b275
import beta284_fm855_retirement_native_review as b284
import b288_drum_only_source_edit as b288
from b275_host_generate import build as make_drum_host
from beta253_lifecycle_emulator import build_tool,sections,sym

BUILD=ROOT/'hardware/ac791n/build'
OUTPUT='B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip'
RAM_TOP=0x01c20000
RESERVE=3072

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def need(cond, message):
    if not cond:raise ValueError('STOP B288: '+message)

def run(cmd:list,log:Path,timeout:int=120):
    p=subprocess.run(list(map(str,cmd)),cwd=ROOT,text=True,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    log.write_text(p.stdout)
    need(p.returncode==0,log.name+' failed: '+p.stdout[-500:])
    return p.stdout

def stage(out:Path,report:dict)->int:
    (out/'receipt.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(out.iterdir()):
            if path!=dest and path.is_file() and path.suffix in (
                 '.c','.h','.S','.o','.elf','.ld','.txt','.log','.json'):
                archive.write(path,path.name)
    with zipfile.ZipFile(dest) as archive:
        need(archive.testzip() is None and 'receipt.json' in archive.namelist(),
             'emitted review archive CRC or receipt')
    print(report['status'])
    print('UPLOAD:',dest)
    print('REVIEW ONLY - NO FWSC / NO HARDWARE FLASH / NO PLAYABLE IMAGE')
    return 0 if report['guards_pass'] else 1

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path,default=b275.ARCH,
        help='exact SHA-pinned B254 native review ZIP')
    parser.add_argument('--source-only',action='store_true',
        help='Generate source and drum host tests only; do not invoke JieLi linker')
    args=parser.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B288_DRUM_ONLY_NATIVE_',dir=BUILD))
    report={
       'status':'START', 'guards_pass':False, 'flash_approved':False,
       'device_access':False,'firmware_generated':False,
       'fm855_auto_overlay_rebased':False,
       'fm855_filter_overlay_rebased':False,
       'hardware_timing_proven':False,
       'runtime_audio_equivalence_proven':False,
       'source_parent':'B254 FM846 + B275 detached drums + B283 R1 diagnostics',
       'architecture':'CPU0 six FM voices + Bass, CPU1 16 drums only',
       'required_minimum_ram_free':RESERVE,
       'previous_b275_static_free_bytes':3428,
       'previous_b275_worker_batch_bytes':2696,
       'candidate_drums_only_batch_bytes':256,
       'note':'FM855 overlays must be relinked against NEW addresses separately',
    }
    try:
        raw=args.baseline.read_bytes()
        need(sha(raw)==b275.ARCH_SHA,'exact B254 fixture hash mismatch')
        with zipfile.ZipFile(args.baseline) as z:
            need(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),
                 'B254 archive CRC/unique members')
            need(sha(z.read('B254_FULL_LINK_REVIEW_ONLY.elf'))==b275.BASE_ELF_SHA,
                 'original B254 ELF hash mismatch')
            for name in z.namelist():
                if '/' not in name and name.endswith(('.c','.h','.o','.ld','.S')):
                    (out/name).write_bytes(z.read(name))
            original_main=z.read('B254_FM846_FLASH_INTERLOCK_REVIEW_ONLY.c').decode()
            transport=z.read('b251_transport.c').decode()
            render=z.read('b250_render.h').decode()
            asm=z.read('b251_entry.S').decode()
        main,tr,hdr,ref_loop,worker_loop=b284.compose_base(original_main,transport,render)
        main,tr,hdr,asm=b288.transform(main,tr,hdr,asm)
        # The generic B251 1ms job timeout begins at publication. Joining
        # only after all seven CPU0 FM blocks may report a false timeout even
        # after the CPU1 ACK is ready. Gate the bounded-overlap design here.
        first=hdr.index('b250_voice(v[0],o[0]);')
        join=hdr.index('link->join(link->ctx,&digest)')
        remaining=hdr.index('for(unsigned i=1u;i<7u;i++)b250_voice(v[i],o[i]);')
        need(first<join<remaining,'CPU1 join must precede six remaining FM voices')
        need('extern uint32_t b275_input_digest(uint32_t h),b275_output_digest(uint32_t h);' in hdr,
             'R1 digest prototypes absent')
        need('return b275_output_digest(2166136261u);' in hdr,
             'single-pass output digest missing')
        report.update(cpu0_voices_before_worker_join=1,
                      worker_join_policy_unchanged=True,
                      full_CPU0_FM_voice_render_before_join=False,
                      b288_r1_diagnostic_header_guard=True)
        (out/'main_b288.c').write_text(main)
        (out/'b251_transport.c').write_text(tr)
        (out/'b250_render.h').write_text(hdr)
        (out/'b251_entry.S').write_text(asm)
        (out/'reference_drum_loop.txt').write_text(ref_loop)
        (out/'detached_drum_loop.txt').write_text(worker_loop)
        policy=b284.prepare_policy()
        (out/'b265_live_b283.c').write_text(policy)
        for header in ('b259_power.h','b265_policy.h'):
            (out/header).write_bytes((ROOT/'scripts'/header).read_bytes())
        need('WORK/FLASH' in policy and 'b283_note_digest' in tr,
             'B283 R1 diagnostic lost')

        host=make_drum_host((ROOT/'scripts/b275/b274_host.c').read_text(),main)
        (out/'b275_host.c').write_text(host)
        flags=['-std=c11','-Wall','-Wextra','-Werror','-O2',
               '-fsanitize=undefined','-fno-sanitize-recover=all']
        run(['cc',*flags,out/'b275_host.c','-o',out/'drum-host'],
            out/'host_compile.log')
        run([out/'drum-host'],out/'host_regression.log')
        (out/'drum-host').unlink()
        # Compile against the generated B288 header, with mock CPU1 callbacks;
        # this catches incorrect extern guards, early/late JOIN placement and
        # ensures all seven CPU0 voice blocks survive DONE/fallback/fatal.
        protocol=ROOT/'scripts/b288/b288_protocol_host.c'
        need(protocol.is_file(),'B288 host handoff regression source missing')
        (out/'b288_protocol_host.c').write_bytes(protocol.read_bytes())
        run(['cc',*flags,'-I',out,out/'b288_protocol_host.c',
             '-o',out/'handoff-host'],out/'handoff_host_compile.log')
        run([out/'handoff-host'],out/'handoff_host_regression.log')
        (out/'handoff-host').unlink()
        run(['cc','-std=c11','-Wall','-Wextra','-Werror',
             '-DB259_HOST_SYNTAX_ONLY','-fsyntax-only','-I',out,
             out/'b265_live_b283.c'],out/'diagnostic_footer_host_syntax.log')
        report['host_drum_equivalence_pass']=True
        report['host_handoff_regression_pass']=True
        report['host_footer_syntax_pass']=True
        report['source_checks_pass']=True
        report['candidate_source_sha256']={
             f:sha((out/f).read_bytes()) for f in
             ('main_b288.c','b251_transport.c','b250_render.h','b251_entry.S',
              'b265_live_b283.c')}
        if args.source_only:
            report['status']='PASS B288 SOURCE/HOST REVIEW ONLY - NO NATIVE LINK'
            report['guards_pass']=True
            return stage(out,report)
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
        import build_beta01 as tc
        source=BUILD/'beta242_fm846_filter_characters_review/source-d3d2bc975f7cae8e127094019ee71abbe6695579aa670e7d4c0b7d15321d295c'
        dirs=[
            ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/hal',
            ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/src',
            BUILD/'beta43_src',ROOT/'hardware/ac791n/project',source,out,
        ]
        need(all(p.is_dir() for p in dirs),'missing pinned JieLi native include directory')
        include=['-I'+str(p.relative_to(ROOT)) for p in dirs]
        flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin',
               '-Wall','-Wno-unused-function']
        build_tool(tc,out,'cc',*flags,*include,'-DB250_REVIEW_PARALLEL',
                   '-DB275_REVIEW_DRUM','-c',out/'main_b288.c','-o',out/'main.o')
        build_tool(tc,out,'cc',*flags,*include,'-DB275_REVIEW_DRUM',
                   '-c',out/'b251_transport.c','-o',out/'transport.o')
        # Critical B288 change: B251 entry.S is the actual owner of BSS batch
        # allocation. Reusing B254 entry.o would silently retain all 2696B.
        build_tool(tc,out,'cc','-c',out/'b251_entry.S','-o',out/'entry.o')
        objects=[out/name for name in ('crt0.o','main.o','bboy_msfa_core.o',
          'b237_state.o','entry.o','hold.o','transport.o','remote.o','guard.o')]
        need(all(f.exists() for f in objects),'missing native linker object')
        linked=out/'B288_DRUM_ONLY_FULL_NATIVE_REVIEW_ONLY.elf'
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b251_start_review',
                   '-T',out/'B252_review.ld',*objects,'-o',linked)
        s=tc.tc('common/bin/objdump','-t',linked)
        d=tc.tc('common/bin/objdump','-d','-j','.text',linked)
        (out/'symbols.txt').write_text(s)
        (out/'text_disassembly.txt').write_text(d)
        (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        image=linked.read_bytes()
        sect=sections(image)
        bss_end=sym(s,'_bss_end')
        free=RAM_TOP-bss_end
        need(free>=RESERVE,'native RAM floor '+str(free))
        need(free>3428,'worker batch did not reclaim memory: '+str(free))
        need(len(sect.get('.text',b''))<0x50000,'linked program text cap')
        need(not any(sect.get(x,b'') for x in ('.sdata','.sbss','.forbidden')),
             'unapproved native memory sections')
        for name in ('b251_batch','b251_compute','b251_idle','b251_start_review',
                     'b251_quiet','b275_worker','b275_snapshot','b275_input_digest',
                     'b275_output_digest','b283_note_digest'):
            need(sym(s,name)>0,'missing linked source symbol '+name)
        # Verify the resident stack size is unchanged, and the test bus fits
        # into the first byte-range of the compiled 256B batch.
        need(sym(s,'b228_stack_top')-sym(s,'b228_stack')==3072,
             'worker stack capacity changed')
        need(sym(s,'b251_batch')==sym(s,'b228_stack_top'),
             'batch moved off end of worker stack')
        need(sym(s,'b251_batch')+256<=bss_end,
             'worker drum bus beyond BSS')
        need('b275_worker' in d and 'b251_compute' in d,
             'native drum-only worker code absent')
        report.update(
            guards_pass=True,
            status='PASS B288 CPU0-FM CPU1-DRUM-ONLY NATIVE REVIEW - NO FWSC',
            native_full_link_elf_sha256=sha(image),
            native_static_free_ram=free,
            ram_margin_above_minimum=free-RESERVE,
            native_bss_end=hex(bss_end),
            native_xip_text_bytes=len(sect.get('.text',b'')),
            native_batch_address=hex(sym(s,'b251_batch')),
            native_worker_stack_bytes=3072,
            original_flash_guard_object_reused=True,
            native_drum_worker_symbol_linked=True,
            compiled_against_original_B254_source=True)
    except (Exception,SystemExit) as exc:
        import traceback
        report['status']='STOP B288: '+type(exc).__name__+': '+str(exc)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    return stage(out,report)

if __name__=='__main__':
    raise SystemExit(main())
