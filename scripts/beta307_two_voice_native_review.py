#!/usr/bin/env python3
"""B307: two-voice CPU0 overlap using exact native B301 integration pipeline.

The B300 runner omitted the pinned B288 b237_filter.h, causing compilation
against the unrelated repository header with INLINE filter logic. Restore the
exact B288 filter + coefficient headers before recompiling the B300 optimized
main. This ensures the original b237_run CALL exists and all nine FM855 hooks
can be rediscovered and verified semantically. REVIEW ONLY: NO FWSC/FLASH.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta276_fm854_drum_rebase_review as prior
import beta290_drum_only_fm855_overlay_native_review as b290
import beta306_cpu_overlap_source_matrix_review as b306

BUILD=ROOT/'hardware/ac791n/build'
B300_NAME='B300_FAST32_CPU0_CPU1_DRUM_NATIVE_REVIEW_ONLY.zip'
B300_SHA='87de65b471487dcf7ea5e1b2b3abb1e04518ebeacfefe1a8d611fca39fbdd22f'
B300_ELF_SHA='2c0cc294d5f5927f56184d1a2410a531584b86be5b0c5e6cba835ce58d5b202a'
B300_MAIN_SHA='87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98'
B288_NAME=b290.B288_NAME
B288_SHA=b290.B288_SHA
B285_NAME=b290.B285_NAME
B285_SHA=b290.B285_SHA
FILTER_SHA='d3dadb7cd54b8d30dcfbd176c40f12c2db691abd397f0e5d3727d23014b8ea2c'
APP=0x02000120
FLASH_APP=0x4120
BANK=0x5a000
RAM_TOP=0x01c20000
RESERVE=3072
B306_NAME='B306_CPU0_CPU1_OVERLAP_SOURCE_MATRIX_REVIEW_ONLY.zip'
B306_SHA='452c8c4c9db1ffccdd43bf891e44fe2c5dcd020fff91735ba9ab82b9bd13a7cc'
OVERLAP_HEADER_SHA='fe407bb019b196659e04a11abb43c119a8d770c8f1649e97724cffe5af6718e4'
OVERLAP_VOICES=2
OUTPUT='B307_CPU0_TWO_VOICE_OVERLAP_NATIVE_REVIEW_ONLY.zip'

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def need(ok:bool,reason:str):
    if not ok:raise ValueError('STOP B307: '+reason)

def locate(name:str,expected:str,prefix:str)->Path:
    choices=[BUILD/name,Path.home()/'Downloads'/name]
    choices+=sorted(BUILD.glob(prefix+'/'+name))
    for p in dict.fromkeys(choices):
        if (p.is_file() and not p.is_symlink()
            and p.stat().st_size<20_000_000 and sha(p.read_bytes())==expected):
            return p
    raise ValueError('STOP B307: missing exact '+name+' SHA '+expected)

def zipped(name:str,expected:str,prefix:str)->zipfile.ZipFile:
    z=zipfile.ZipFile(locate(name,expected,prefix))
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names))
         and not any(n.startswith('/') or '..' in n.split('/') for n in names),
         'source ZIP CRC/duplicate/unsafe '+name)
    return z

def section_image(elf:bytes,sy:dict)->bytes:
    sections=prior.elf_sections(elf)
    need({'.text','.ram_text','.data','.bss'}<=set(sections)
         and sections['.text'][0]==APP,'linked native section geometry')
    need(prior.sym(sy,'_rt_load')==APP+len(sections['.text'][1])
         and prior.sym(sy,'_data_load')==
             prior.sym(sy,'_rt_load')+len(sections['.ram_text'][1]),
         'native ELF program load order')
    image=sections['.text'][1]+sections['.ram_text'][1]+sections['.data'][1]
    need(175000<len(image)<195000 and len(image)%4==0
         and image.count(b'FM-1_994')==2,
         'native program extent/identity, review placeholder')
    return image

def hook_sites(image:bytes,sy:dict,dis:str):
    # These are *semantic* anchors; never infer a patch merely from
    # proximity to B290's old addresses. Every site must be an actual call
    # to its original exact symbol with the correct 32-bit encoded opcode.
    instr=[]
    for line in dis.splitlines():
        m=re.match(r'^\s*([0-9a-f]+):[^\n]*\bcall\b[^\n]*<([^\s:]+)\s*:',line)
        if m:instr.append((int(m.group(1),16),m.group(2)))
    def callers(name:str):return [a for a,n in instr if n==name]
    def owners(source:str,callee:str):
        start=prior.sym(sy,source)
        # Exact function length from output symbol table is checked below
        # using caller range against next nonlocal entry.
        return [a for a in callers(callee) if start<=a<start+0x2000]
    def just_one(xs:list,tag:str):
        need(len(xs)==1,tag+' call count '+str(len(xs))+' '+str([hex(a) for a in xs]))
        return xs[0]

    show=just_one(owners('fm1_cstart','show_normal'),'init->show_normal')
    quiet_flash=just_one(owners('b254_flash_guard','b251_quiet'),'flash-guard quiet')
    quiet_audio=just_one(owners('bb_audio_stop','b251_quiet'),'audio-stop quiet')
    filt=just_one(owners('bb76_insert_bus','b237_run'),'original resonant filter')
    # Identical original source context: csync ; sti ; CALL bb_audio_service.
    lines=dis.splitlines()
    poll=[]
    for i,line in enumerate(lines):
        m=re.match(r'^\s*([0-9a-f]+):[^\n]*\bcall\b[^\n]*<bb_audio_service\s*:',line)
        # Two source loops contain csync/sti/audio_service. B290 patched
        # ONLY the second one: the call immediately followed by reading
        # the live TIMER register (literal 67588 / 0x10804).
        if (m and i>=2 and i+1<len(lines) and
            'sti' in lines[i-1] and 'csync' in lines[i-2] and
            re.search(r'\br0 = 67588\b',lines[i+1])):
            poll.append(int(m.group(1),16))
    audio=just_one(poll,'audio-service after irq restore')

    # Four FM synth performance footer calls: four adjacent text rows at
    # y=220 with x coordinates 75,114,144,185, following old B290 UI ABI.
    footer=[]
    for x in (75,114,144,185):
        hits=[]
        for i,line in enumerate(lines):
            m=re.match(r'^\s*([0-9a-f]+):[^\n]*\bcall\b[^\n]*<bb903_text\s*:',line)
            if not m:continue
            preceding='\n'.join(lines[max(i-8,0):i])
            if (re.search(r'\br2 = '+str(x)+r'\b',preceding) and
                re.search(r'\br3 = 220\b',preceding)):
                hits.append(int(m.group(1),16))
        footer.append(just_one(hits,'FM footer x='+str(x)))
    need(footer==sorted(footer) and footer[-1]-footer[0]<120,
         'FM footer original 4-row layout changed')

    spec=[
        (show,'show_normal','b265_prepare'),
        (audio,'bb_audio_service','b265_poll'),
        (quiet_flash,'b251_quiet','b265_flash_quiet'),
        (quiet_audio,'b251_quiet','b265_audio_quiet'),
        *[(a,'bb903_text','b265_footer') for a in footer],
        (filt,'b237_run','b271_filter')
    ]
    need(len(spec)==9 and len({p[0] for p in spec})==9,
         'missing/duplicated nine hook sites')
    hooks=[]
    for addr,old,new in spec:
        expected=prior.op_call(addr,prior.sym(sy,old))
        actual=image[addr-APP:addr-APP+4]
        need(actual==expected and (addr,old) in instr,
             'original encoded native CALL mismatch '+hex(addr)+' '+old)
        hooks.append(dict(address=hex(addr),original=old,
                          replacement=new,before=actual.hex()))
    return hooks

def main()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--preflight-only',action='store_true')
    options=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B307_TWO_VOICE_NATIVE_',dir=BUILD))
    receipt={'status':'STOP B307: not complete','guards_pass':False,
             'firmware_generated':False,'flash_approved':False,
             'device_access':False,'hardware_timing_proven':False}
    try:
        with zipped(B300_NAME,B300_SHA,'B300_FAST32_NATIVE_*') as source, \
             zipped(B288_NAME,B288_SHA,'B288_DRUM_ONLY_NATIVE_*') as prior288, \
             zipped(B285_NAME,B285_SHA,'B276_FM854_DRUM_*') as old:
            r=json.loads(source.read('receipt.json'))
            need(r.get('guards_pass') is True and
                 r.get('native_compiled') is True and
                 r.get('native_elf_sha256')==B300_ELF_SHA and
                 r.get('optimized_main_sha256')==B300_MAIN_SHA and
                 r.get('native_static_free_ram')==5876 and
                 r.get('host_exact_samples')==1280000,
                 'B300 native/bit parity acceptance')
            need(sha(source.read('B300_FAST32_FULL_NATIVE_REVIEW_ONLY.elf'))==B300_ELF_SHA
                 and sha(source.read('main_b300.c'))==B300_MAIN_SHA,
                 'actual B300 ELF/source SHA')
            r285=json.loads(old.read('receipt.json'))
            need(r285.get('guards_pass') is True and
                 r285.get('auto_core_overlay_rebased') is True and
                 r285.get('resonant_fast_overlay_rebased') is True and
                 b'WORK/FLASH' in old.read('b265_live.c'),
                 'original B285 overlay/policy acceptance')
            hdr=prior288.read('b237_filter.h')
            need(sha(hdr)==FILTER_SHA and
                 hdr.count(b'int64_t b237_run(b237_filter *s,int64_t input);')==1
                 and b'static inline int64_t b237_run(' not in hdr,
                 'B288 original EXTERNAL filter declaration drift')
            # This is the missing compiler prerequisite in B300: the
            # old pinned header DECLARES an external filter function.
            # The repository's other header implements it inline and
            # silently changes the linked filter behaviour and 9th hook.
            (out/'b237_filter.h').write_bytes(hdr)
            for name in ('main_b300.c','B252_review.ld','crt0.o',
                         'bboy_msfa_core.o','b237_state.o','entry.o','hold.o',
                         'transport.o','remote.o','guard.o','b250_render.h','b251_entry.S'):
                (out/name).write_bytes(source.read(name))
            # B307 one intentional change to the EXACT previously accepted
            # B300/B301 native input: replace the original one-voice
            # scheduling header with pinned B306 two-voice review source.
            # No CPU1 deadline, transport, serial DSP or mixer changes.
            original_render=source.read('b250_render.h')
            need(sha(original_render)==b306.HEADER_SHA and
                 sha(out.joinpath('b250_render.h').read_bytes())==b306.HEADER_SHA,
                 'original B301/B300 renderer SHA drift')
            with zipped(B306_NAME,B306_SHA,'B306_CPU_OVERLAP_*') as overlap:
                evidence=json.loads(overlap.read('receipt.json'))
                need(evidence.get('guards_pass') is True and
                     evidence.get('status')==
                        'PASS B306 4/4 SOURCE OVERLAP VARIANTS, 20 HOST HANDOFF CASES - NO FWSC' and
                     evidence.get('actual_fm857_worker_header_sha256')==b306.HEADER_SHA and
                     evidence.get('exact_b301_native_zip_sha256')==
                        '72c4d4d6590f2c4f58af4775ddb1a368c83e7e6b4acde0fd5629ebad2b1d60c6' and
                     len(evidence.get('variants',[]))==4 and
                     all(v.get('all_five_host_mock_cases_pass') is True
                         for v in evidence['variants']) and
                     evidence.get('flash_approved') is False and
                     evidence.get('native_compiled') is False,
                     'B306 pinned 20/20 host source review failed')
                variant=overlap.read(
                   'CPU0_2_VOICES_BEFORE_JOIN_REVIEW_ONLY/b250_render.h')
                need(sha(variant)==OVERLAP_HEADER_SHA and
                     evidence['variants'][1]['header_sha256']==OVERLAP_HEADER_SHA and
                     variant==b306.variant(original_render.decode('utf-8'),
                                           OVERLAP_VOICES).encode('utf-8'),
                     'two-voice source changes extend beyond two loop bounds')
                # B301's original B288 host mock deliberately asserts
                # rendered==1 before join. This exact two-voice variant MUST
                # be paired with its SHA-pinned B306 adapted handoff mock.
                # Preserve all five DONE/QUIESCENT/NO_JOB/DIGEST/FATAL cases.
                handoff=overlap.read(
                   'CPU0_2_VOICES_BEFORE_JOIN_REVIEW_ONLY/b288_protocol_host.c')
                original_handoff=prior288.read('b288_protocol_host.c')
                need(sha(handoff)==
                     evidence['variants'][1]['host_fixture_sha256'] and
                     handoff==b306.test_fixture(
                         original_handoff.decode('utf-8'),OVERLAP_VOICES
                         ).encode('utf-8') and
                     handoff.count(b'assert(rendered==2u);')==2 and
                     b'assert(rendered==1u);' not in handoff,
                     'B306 two-voice mock fixture/hash/expected join drift')
            (out/'b250_render.h').write_bytes(variant)
            (out/'b288_protocol_host.c').write_bytes(handoff)
            need(sha((out/'b250_render.h').read_bytes())==OVERLAP_HEADER_SHA,
                 'staged two-voice renderer drift')
            for name in ('b237_coeff.h','b237_state.c','b247_protocol.h',
                         'bboy_msfa_core.h'):
                (out/name).write_bytes(prior288.read(name))
            for name in ('b265_live.c','b265_policy.h','b265_policy_host.c',
                         'b259_power.h','runtime.c','b271_fast.c',
                         'b271_fast.h','b271_fast_host.c'):
                (out/name).write_bytes(old.read(name))
            need(prior288.read('b237_coeff.h')==old.read('b237_coeff.h')
                 and prior288.read('b237_filter.h')==old.read('b237_filter.h'),
                 'original B271 filter ABI changed')

            sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
            import build_beta01 as tc
            from beta253_lifecycle_emulator import build_tool
            source_root=BUILD/'beta242_fm846_filter_characters_review/source-d3d2bc975f7cae8e127094019ee71abbe6695579aa670e7d4c0b7d15321d295c'
            dirs=[ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/hal',
                  ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/src',
                  BUILD/'beta43_src',ROOT/'hardware/ac791n/project',
                  source_root,out]
            need(all(p.is_dir() for p in dirs),
                 'native toolchain include directories absent')
            includes=['-I'+str(p.relative_to(ROOT)) for p in dirs]
            flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin',
                   '-Wall','-Wno-unused-function']
            # With source in out, quoted b237_filter.h resolves to the
            # byte-exact B288 header, not the differing repository version.
            build_tool(tc,out,'cc',*flags,*includes,
                       '-DB250_REVIEW_PARALLEL','-DB275_REVIEW_DRUM',
                       '-c',out/'main_b300.c','-o',out/'main.o')
            objects=[out/n for n in ('crt0.o','main.o','bboy_msfa_core.o',
                          'b237_state.o','entry.o','hold.o','transport.o',
                          'remote.o','guard.o')]
            elf=out/'B301_FAST32_FILTER_CALL_NATIVE_REVIEW_ONLY.elf'
            build_tool(tc,out,'pi32v2/bin/ld','--gc-sections',
                       '-u','b251_start_review','-T',out/'B252_review.ld',
                       *objects,'-o',elf)
            sytext=tc.tc('common/bin/objdump','-t',elf)
            dis=tc.tc('common/bin/objdump','-d','-j','.text',elf)
            (out/'symbols.txt').write_text(sytext)
            (out/'text_disassembly.txt').write_text(dis)
            (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',elf))
            sy=prior.symbols(sytext)
            base=section_image(elf.read_bytes(),sy)
            need(RAM_TOP-prior.sym(sy,'_bss_end')==5876
                 and prior.sym(sy,'b228_stack_top')-prior.sym(sy,'b228_stack')==3072
                 and prior.sym(sy,'b251_batch')==prior.sym(sy,'b228_stack_top'),
                 'RAM/B251 stack/job geometry changed')
            hooks=hook_sites(base,sy,dis)
            (out/'B307_TWO_VOICE_NATIVE_PARENT_APP_REVIEW_ONLY.bin').write_bytes(base)
            receipt.update(native_compiled=True,
                           cpu0_voices_before_join=2,
                           cpu0_voices_after_join=5,
                           cpu1_drums_unchanged=16,
                           exact_b306_zip_sha256=B306_SHA,
                           two_voice_render_header_sha256=OVERLAP_HEADER_SHA,
                           two_voice_host_fixture_sha256=sha(handoff),
                           original_fm857_render_header_sha256=b306.HEADER_SHA,
                           original_24k_worker_guard_unchanged=True,
                           original_120k_half_guard_unchanged=True,
                           native_elf_sha256=sha(elf.read_bytes()),
                           native_parent_sha256=sha(base),
                           native_parent_bytes=len(base),
                           original_nine_hooks=hooks,
                           original_b288_filter_header_restored=True,
                           pinned_filter_header_sha256=FILTER_SHA,
                           native_static_free_ram=5876,
                           original_b300_fast_drum_code_sha256=B300_MAIN_SHA,
                           b300_proof_zip_sha256=B300_SHA)
            if options.preflight_only:
                receipt.update(guards_pass=True,
                   status='PASS B301 FILTER HOOK / 9 CALLS PREFLIGHT ONLY - NO OVERLAY',
                   firmware_generated=False)
            else:
                aliases=b290.aliases_from_b285(old,sy)
                # Original host handoff, resonant filter and auto-core source
                # regression gates replay before any native overlay link.
                hostflags=['cc','-std=c11','-O2','-Wall','-Wextra',
                           '-Werror','-fsanitize=undefined','-fno-sanitize-recover=all']
                b290.host_run([*hostflags,'-I',out,out/'b288_protocol_host.c',
                              '-o',out/'handoff_host'],out,'handoff_compile.log')
                b290.host_run([out/'handoff_host'],out,'handoff_regression.log')
                (out/'handoff_host').unlink()
                b290.host_run([*hostflags,'-I',out,out/'b271_fast.c',
                               out/'b271_fast_host.c',out/'b237_state.c',
                               '-o',out/'filter_host'],out,'filter_compile.log')
                b290.host_run([out/'filter_host'],out,'filter_regression.log')
                (out/'filter_host').unlink()
                b290.host_run(['cc','-std=c11','-Wall','-Wextra','-Werror',
                              '-DB259_HOST_SYNTAX_ONLY','-fsyntax-only',
                              '-I',out,out/'b265_live.c'],out,'auto_syntax.log')

                start_auto=APP+len(base)
                prior.write_ld(out/'auto_overlay.ld',aliases,start_auto,'b265_prepare')
                aflags=['-std=c11','-Os','-ffunction-sections','-fdata-sections',
                        '-fno-builtin','-Wall','-Werror']
                prior.native_tool(tc,out,'cc',*aflags,'-I',out,
                                  '-c',out/'b265_live.c','-o',out/'auto_overlay.o')
                prior.native_tool(tc,out,'cc',*aflags,'-ffreestanding','-I',out,
                                  '-c',out/'runtime.c','-o',out/'runtime.o')
                roots=[v for n in prior.AUTO_ROOTS for v in ('-u',n)]
                aelf=out/'B301_AUTO_REBASED_REVIEW_ONLY.elf'
                prior.native_tool(tc,out,'pi32v2/bin/ld','--gc-sections',*roots,
                                  '-T',out/'auto_overlay.ld',
                                  out/'auto_overlay.o',out/'runtime.o','-o',aelf)
                asytext=prior.native_tool(tc,out,'common/bin/objdump','-t',aelf)
                (out/'auto_overlay_symbols.txt').write_text(asytext)
                (out/'auto_overlay_disassembly.txt').write_text(
                     prior.native_tool(tc,out,'common/bin/objdump','-d','-j','.text',aelf))
                (out/'auto_overlay_sections.txt').write_text(
                     prior.native_tool(tc,out,'common/bin/objdump','-h',aelf))
                asy=prior.symbols(asytext)
                asec=prior.elf_sections(aelf.read_bytes())
                need(asec['.text'][0]==start_auto
                     and 0<len(asec['.text'][1])<16384
                     and prior.sym(asy,'b265_prepare')==start_auto,
                     'automatic core overlay displaced')
                need(all(not asec.get(x,(0,b''))[1]
                         for x in ('.data','.bss','.sdata','.sbss','.ram_text','.forbidden')),
                     'auto overlay added static RAM')

                start_filter=start_auto+len(asec['.text'][1])
                prior.write_ld(out/'fast_overlay.ld',
                    {'b237_run':prior.sym(sy,'b237_run')},
                    start_filter,'b271_filter')
                prior.native_tool(tc,out,'cc',*aflags,'-I',out,
                                  '-c',out/'b271_fast.c','-o',out/'fast_overlay.o')
                felf=out/'B301_FAST_FILTER_REBASED_REVIEW_ONLY.elf'
                prior.native_tool(tc,out,'pi32v2/bin/ld','--gc-sections',
                                  '-u','b271_filter','-T',out/'fast_overlay.ld',
                                  out/'fast_overlay.o','-o',felf)
                fsytext=prior.native_tool(tc,out,'common/bin/objdump','-t',felf)
                fd=prior.native_tool(tc,out,'common/bin/objdump','-d','-j','.text',felf)
                (out/'fast_overlay_symbols.txt').write_text(fsytext)
                (out/'fast_overlay_disassembly.txt').write_text(fd)
                (out/'fast_overlay_sections.txt').write_text(
                    prior.native_tool(tc,out,'common/bin/objdump','-h',felf))
                fsy=prior.symbols(fsytext)
                fs=prior.elf_sections(felf.read_bytes())
                need(fs['.text'][0]==start_filter and
                     0<len(fs['.text'][1])<=8192 and
                     'b237_run' in fd and 'b271_filter' in fd,
                     'B271 filter overlay displaced / ABI changed')
                need(all(not fs.get(x,(0,b''))[1]
                         for x in ('.data','.bss','.sdata','.sbss','.ram_text','.forbidden')),
                     'filter overlay added static RAM')
                output=bytearray(base)
                for h in hooks:
                    addr=int(h['address'],16)
                    dest=prior.sym(fsy if h['replacement']=='b271_filter' else asy,
                                   h['replacement'])
                    replacement=prior.op_call(addr,dest)
                    pos=addr-APP
                    need(output[pos:pos+4].hex()==h['before'],
                         'prepatch call changed '+h['address'])
                    output[pos:pos+4]=replacement
                    h['destination']=hex(dest)
                    h['after']=replacement.hex()
                allowed={int(h['address'],16)-APP+k for h in hooks for k in range(4)}
                need(all(i in allowed or b==a for i,(a,b) in enumerate(zip(base,output))),
                     'unapproved native parent changes')
                output.extend(asec['.text'][1])
                output.extend(fs['.text'][1])
                gap=BANK-FLASH_APP-len(output)
                need(gap>=4096 and len(output)<0x40000,
                     'code to protected ROM bank gap')
                (out/'B307_TWO_VOICE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin').write_bytes(output)
                receipt.update(
                    guards_pass=True,
                    status='PASS B307 TWO-VOICE CPU0/CPU1 + FM855 AUTO/FILTER NATIVE - NO FWSC',
                    all_nine_calls_exclusively_patched=True,
                    auto_overlay_rebased=True,
                    resonant_fast_overlay_rebased=True,
                    auto_overlay_bytes=len(asec['.text'][1]),
                    fast_overlay_bytes=len(fs['.text'][1]),
                    remaining_app_to_bank_gap=gap,
                    rebased_app_sha256=sha(output),
                    rebased_app_bytes=len(output),
                    host_regressions_passed=True,
                    hardware_timing_proven=False,
                    physical_crackle_fixed=False)
    except (Exception,SystemExit) as e:
        receipt['guards_pass']=False
        receipt['status']='STOP B307: '+type(e).__name__+': '+str(e)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if (p.is_file() and p!=dest and
                p.suffix in ('.c','.h','.S','.ld','.txt','.log','.o','.elf','.bin','.json')):
                z.write(p,p.name)
    with zipfile.ZipFile(dest) as z:
        need(z.testzip() is None,'B307 output ZIP CRC')
    print(receipt['status'])
    print('UPLOAD:',dest)
    print('NO FLASHABLE FWSC / DO NOT FLASH')
    return 0 if receipt.get('guards_pass') else 1

if __name__=='__main__':raise SystemExit(main())
