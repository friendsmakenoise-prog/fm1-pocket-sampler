#!/usr/bin/env python3
"""B290: rebase FM851 auto-core & FM854 fast filter on exact B288 native ELF.

NO FIRMWARE. NO FWSC. NO USB/DEVICE ACCESS. All original nine call sites
must match actual B288 disassembly and encoding before any appended overlays.
The parent is FM846-source native B288, not byte-identical FM854 or FM855.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta276_fm854_drum_rebase_review as prior

BUILD=ROOT/'hardware/ac791n/build'
B288_NAME='B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip'
B288_SHA='2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37'
B288_ELF_SHA='c7098ca626d109dcb8fd14271f585cd5d6198f60b085a0a45a340e717f21acd5'
B288_APP_SHA='88d4d9ed0a3f4cb9bf7aca778459f4dfde3e36aa115e3c2fbca990388b39ed0e'
B285_NAME='B285_FM855_RETIREMENT_OVERLAY_NATIVE_REVIEW_ONLY.zip'
B285_SHA='6b7441ad14192aee239932a795524a4ca3a43d2967a2c5c19964a21ce85b48f2'
APP=0x02000120
FLASH_APP=0x4120
BANK_START=0x5a000
RAM_TOP=0x01c20000
FREE=5876
RESERVE=3072
BASE_BYTES=182232
OUTPUT='B290_DRUM_ONLY_FM855_DIAGNOSTIC_OVERLAY_NATIVE_REVIEW_ONLY.zip'

# These nine addresses are independently identified in the actual B288
# linked text_disassembly, not taken from B276/B285's displaced addresses.
AUTO_HOOKS=(
  (0x0201cdc4,'show_normal','b265_prepare'),
  (0x0201b004,'bb_audio_service','b265_poll'),
  (0x0201ea60,'b251_quiet','b265_flash_quiet'),
  (0x02000ce4,'b251_quiet','b265_audio_quiet'),
  (0x0200b776,'bb903_text','b265_footer'),
  (0x0200b78c,'bb903_text','b265_footer'),
  (0x0200b7a2,'bb903_text','b265_footer'),
  (0x0200b7b6,'bb903_text','b265_footer'),
)
FILTER_HOOK=(0x02001988,'b237_run','b271_filter')

def digest(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,detail:str):
    if not ok:raise ValueError('STOP B290: '+detail)

def locate(name:str,expected:str)->Path:
    candidates=[BUILD/name,prior.ASSETS/name,Path.home()/'Downloads'/name]
    # Review outputs live in unique native build subfolders.
    if name==B288_NAME:candidates+=sorted(BUILD.glob('B288_DRUM_ONLY_NATIVE_*/'+name))
    if name==B285_NAME:candidates+=sorted(BUILD.glob('B276_FM854_DRUM_*/'+name))
    matches=[p for p in dict.fromkeys(candidates) if
             p.is_file() and not p.is_symlink() and
             0<p.stat().st_size<=20_000_000 and digest(p.read_bytes())==expected]
    need(bool(matches),'missing pinned archive '+name+' / wrong SHA-256')
    return matches[0]

def load_pins():
    first=locate(B288_NAME,B288_SHA)
    second=locate(B285_NAME,B285_SHA)
    native=zipfile.ZipFile(first);old=zipfile.ZipFile(second)
    for title,z in (('B288',native),('B285',old)):
        names=z.namelist()
        need(z.testzip() is None and len(names)==len(set(names)) and
             not any(name.startswith('/') or '..' in name.split('/') for name in names),
             title+' ZIP integrity, uniqueness or unsafe member')
        receipt=json.loads(z.read('receipt.json'))
        need(receipt.get('guards_pass') is True and
             receipt.get('flash_approved') is False and
             receipt.get('firmware_generated') is False,
             title+' immutable review source not accepted')
    r288=json.loads(native.read('receipt.json'))
    r285=json.loads(old.read('receipt.json'))
    need(r288['native_static_free_ram']==FREE and
         r288['native_worker_stack_bytes']==3072 and
         r288['host_handoff_regression_pass'] is True and
         r288['host_drum_equivalence_pass'] is True and
         r288['architecture']=='CPU0 six FM voices + Bass, CPU1 16 drums only',
         'B288 native worker / static RAM provenance')
    elf=native.read('B288_DRUM_ONLY_FULL_NATIVE_REVIEW_ONLY.elf')
    need(digest(elf)==B288_ELF_SHA==r288['native_full_link_elf_sha256'],
         'exact B288 native ELF')
    need(r285['auto_core_overlay_rebased'] is True and
         r285['resonant_fast_overlay_rebased'] is True and
         b'WORK/FLASH' in old.read('b265_live.c'),
         'B285 R1 diagnostic source/overlay acceptance')
    return native,old,elf,r288,r285

def parent_image(elf:bytes,sy:dict):
    sec=prior.elf_sections(elf)
    need({'.text','.ram_text','.data','.bss'}<=set(sec),'linked sections')
    need(sec['.text'][0]==APP,'XIP .text address')
    need(prior.sym(sy,'_rt_load')==APP+len(sec['.text'][1]),
         'RAM text load order')
    need(prior.sym(sy,'_data_load')==
         prior.sym(sy,'_rt_load')+len(sec['.ram_text'][1]),
         'static data load order')
    image=sec['.text'][1]+sec['.ram_text'][1]+sec['.data'][1]
    need(len(image)==BASE_BYTES and digest(image)==B288_APP_SHA,
         'B288 authentic load image byte comparison')
    need(prior.sym(sy,'_bss_end')==RAM_TOP-FREE and
         RAM_TOP-prior.sym(sy,'_bss_end')>=RESERVE,
         'B288 RAM geometry')
    need(image.count(b'FM-1_994')==2,
         'native test marker changed')
    return image,sec

def aliases_from_b285(old:zipfile.ZipFile,sy:dict)->dict:
    lines=old.read('auto_overlay.ld').decode()
    names=re.findall(r'^([A-Za-z_]\w*) = 0x[0-9a-f]{8};$',lines,re.M)
    need(40<=len(names)<=80 and len(set(names))==len(names),
         'B285 auto overlay ABI aliases ambiguous')
    mapping={name:prior.sym(sy,name) for name in names}
    need({'b251_batch','b251_start_review','b251_quiet','b250_audio_fault',
          'show_normal','bb_audio_service','b254_flash_guard'}<=set(mapping),
         'missing critical CPU1/flash/auto-core aliases')
    return mapping

def host_run(args:list[str],out:Path,name:str):
    proc=subprocess.run(list(map(str,args)),cwd=ROOT,stdout=subprocess.PIPE,
       stderr=subprocess.STDOUT,text=True,timeout=120)
    (out/name).write_text(proc.stdout)
    need(proc.returncode==0,'host test '+name+' failed: '+proc.stdout[-400:])

def save(out:Path,report:dict)->int:
    report.update(stage='B290_NATIVE_AUTO_FILTER_REBASE_REVIEW',
       device_access=False,fwsc_generated=False,firmware_generated=False,
       flash_approved=False,physical_flash_approved=False,
       hardware_timing_proven=False,hardware_save_reset_fixed=False,
       user_sound_library_modified=False,
       b288_zip_sha256=B288_SHA,b288_elf_sha256=B288_ELF_SHA,
       b285_diagnostic_source_zip_sha256=B285_SHA)
    (out/'receipt.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if p.is_file() and p!=dest and p.suffix in (
                 '.json','.c','.h','.ld','.txt','.log','.o','.elf','.bin'):
                z.write(p,p.name)
    with zipfile.ZipFile(dest) as z:
        need(z.testzip() is None and 'receipt.json' in z.namelist(),
             'output ZIP CRC and receipt')
    print(report['status'])
    print('UPLOAD:',dest)
    print('REVIEW ONLY / DO NOT FLASH / NO FWSC')
    return 0 if report.get('guards_pass') else 1

def run()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--preflight-only',action='store_true',
                    help='Validate exact native app, all B288 call sites and source ABIs')
    args=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B290_DRUM_NATIVE_REBASE_',dir=BUILD))
    report=dict(status='START',guards_pass=False,
                auto_overlay_rebased=False,resonant_fast_overlay_rebased=False,
                all_nine_calls_exclusively_patched=False,
                static_ram_free=None,remaining_app_to_bank_gap=None)
    try:
        native,old,elf,r288,r285=load_pins()
        sytext=native.read('symbols.txt').decode()
        sy=prior.symbols(sytext)
        base,sec=parent_image(elf,sy)
        (out/'B288_parent_app_load.bin').write_bytes(base)
        dis=native.read('text_disassembly.txt').decode()
        prior.AUTO_HOOKS=AUTO_HOOKS
        prior.FILTER_HOOK=FILTER_HOOK
        hooks=prior.verify_hook_source(base,sy,dis)
        need(len(hooks)==9,'original B288 expected nine exact hooks')
        aliases=aliases_from_b285(old,sy)
        report.update(static_ram_free=RAM_TOP-prior.sym(sy,'_bss_end'),
           original_b288_app_sha256=B288_APP_SHA,
           b288_native_elf_sha256=B288_ELF_SHA,
           verified_original_hooks=hooks,
           rebased_external_alias_count=len(aliases))
        if args.preflight_only:
            report.update(guards_pass=True,
              status='PASS B290 EXACT NATIVE SOURCE PREFLIGHT ONLY - NO OVERLAYS COMPILED')
            return save(out,report)

        for name in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h',
                     'b237_filter.h','b237_coeff.h','b237_state.c','b288_protocol_host.c'):
            (out/name).write_bytes(native.read(name))
        for name in ('b265_live.c','b265_policy.h','b265_policy_host.c',
                     'b259_power.h','runtime.c',
                     'b271_fast.c','b271_fast.h','b271_fast_host.c'):
            (out/name).write_bytes(old.read(name))
        need(native.read('b237_filter.h')==old.read('b237_filter.h') and
             native.read('b237_coeff.h')==old.read('b237_coeff.h'),
             'B271 filter ABI differs from actual B288')
        need(b'WORK/FLASH' in (out/'b265_live.c').read_bytes(),
             'B283 R1 diagnostic footer missing')
        # Replay host gates before JieLi target compilation.
        flags=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',
               '-fsanitize=undefined','-fno-sanitize-recover=all']
        host_run([*flags,'-I',out,out/'b288_protocol_host.c','-o',out/'handoff_host'],
                 out,'handoff_host_compile.log')
        host_run([out/'handoff_host'],out,'handoff_host_regression.log')
        (out/'handoff_host').unlink()
        host_run([*flags,'-I',out,out/'b271_fast.c',out/'b271_fast_host.c',
                  out/'b237_state.c','-o',out/'filter_host'],
                 out,'filter_host_compile.log')
        host_run([out/'filter_host'],out,'filter_host_regression.log')
        (out/'filter_host').unlink()
        host_run(['cc','-std=c11','-Wall','-Wextra','-Werror',
                 '-DB259_HOST_SYNTAX_ONLY','-fsyntax-only','-I',out,
                 out/'b265_live.c'],out,'auto_host_syntax.log')
        report['host_regressions_passed']=True

        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
        import build_beta01 as tc
        flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections',
               '-fno-builtin','-Wall','-Werror']
        start_auto=APP+len(base)
        prior.write_ld(out/'auto_overlay.ld',aliases,start_auto,'b265_prepare')
        auto_obj=out/'auto_overlay.o'
        rtobj=out/'runtime.o'
        auto_elf=out/'B290_AUTO_CORE_REBASED_REVIEW_ONLY.elf'
        prior.native_tool(tc,out,'cc',*flags,'-I',out,'-c',out/'b265_live.c','-o',auto_obj)
        prior.native_tool(tc,out,'cc',*flags,'-ffreestanding','-I',out,
                          '-c',out/'runtime.c','-o',rtobj)
        auto_roots=[v for n in prior.AUTO_ROOTS for v in ('-u',n)]
        prior.native_tool(tc,out,'pi32v2/bin/ld','--gc-sections',*auto_roots,
                          '-T',out/'auto_overlay.ld',auto_obj,rtobj,'-o',auto_elf)
        asytext=prior.native_tool(tc,out,'common/bin/objdump','-t',auto_elf)
        (out/'auto_overlay_symbols.txt').write_text(asytext)
        (out/'auto_overlay_disassembly.txt').write_text(
            prior.native_tool(tc,out,'common/bin/objdump','-d','-j','.text',auto_elf))
        (out/'auto_overlay_sections.txt').write_text(
            prior.native_tool(tc,out,'common/bin/objdump','-h',auto_elf))
        asy=prior.symbols(asytext); asec=prior.elf_sections(auto_elf.read_bytes())
        need(asec['.text'][0]==start_auto,'auto-core location')
        abytes=asec['.text'][1]
        need(0<len(abytes)<16384,'auto-core code bounds')
        need(all(not asec.get(name,(0,b''))[1] for name in
            ('.data','.bss','.sdata','.sbss','.ram_text','.forbidden')),
            'auto-core overlay unexpectedly allocated RAM')
        need(prior.sym(asy,'b265_prepare')==start_auto,
             'B265 automatic-core entry moved')
        report['auto_overlay_rebased']=True

        start_filter=start_auto+len(abytes)
        prior.write_ld(out/'fast_overlay.ld',
                       {'b237_run':prior.sym(sy,'b237_run')},
                       start_filter,'b271_filter')
        felf=out/'B290_RESONANT_FAST_REBASED_REVIEW_ONLY.elf'
        prior.native_tool(tc,out,'cc',*flags,'-I',out,'-c',
                          out/'b271_fast.c','-o',out/'fast_overlay.o')
        prior.native_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b271_filter',
                          '-T',out/'fast_overlay.ld',out/'fast_overlay.o','-o',felf)
        fsytext=prior.native_tool(tc,out,'common/bin/objdump','-t',felf)
        (out/'fast_overlay_symbols.txt').write_text(fsytext)
        fd=prior.native_tool(tc,out,'common/bin/objdump','-d','-j','.text',felf)
        (out/'fast_overlay_disassembly.txt').write_text(fd)
        (out/'fast_overlay_sections.txt').write_text(
            prior.native_tool(tc,out,'common/bin/objdump','-h',felf))
        fsy=prior.symbols(fsytext);fsec=prior.elf_sections(felf.read_bytes())
        need(fsec['.text'][0]==start_filter,
             'resonant filter overlay location')
        fbytes=fsec['.text'][1]
        need(0<len(fbytes)<=8192,'filter code bounds')
        need(all(not fsec.get(name,(0,b''))[1] for name in
            ('.data','.bss','.sdata','.sbss','.ram_text','.forbidden')),
            'filter overlay unexpectedly allocated RAM')
        need('b237_run' in fd and 'b271_filter' in fd,
             'existing filter fallback path missing')
        report['resonant_fast_overlay_rebased']=True

        output=bytearray(base)
        patch_details=[]
        for h in hooks:
            pc=int(h['address'],16)
            target=h['replacement']
            dest=prior.sym(fsy if target=='b271_filter' else asy,target)
            value=prior.op_call(pc,dest)
            pos=pc-APP
            need(output[pos:pos+4].hex()==h['before'],
                 'pre-patch hook drift '+hex(pc))
            output[pos:pos+4]=value
            patch_details.append(dict(**h,destination=hex(dest),after=value.hex()))
        allowed={int(x['address'],16)-APP+i for x in hooks for i in range(4)}
        need(all(i in allowed or a==b for i,(a,b) in
              enumerate(zip(base,output))),
             'unapproved original application patch')
        output.extend(abytes)
        output.extend(fbytes)
        free=RAM_TOP-prior.sym(sy,'_bss_end')
        gap=BANK_START-FLASH_APP-len(output)
        need(free==FREE and free>=RESERVE and gap>=4096,
             'static SRAM reserve / protected bank gap')
        (out/'B290_REBASED_APP_BINARY_REVIEW_ONLY_DO_NOT_FLASH.bin').write_bytes(output)
        report.update(
           guards_pass=True,
           status='PASS B290 DRUM-ONLY FM855-BEHAVIOUR NATIVE OVERLAY REBASE - REVIEW ONLY',
           all_nine_calls_exclusively_patched=True,
           rebased_app_sha256=digest(output),
           rebased_app_bytes=len(output),
           remaining_app_to_bank_gap=gap,
           static_ram_free=free,
           auto_overlay_bytes=len(abytes),
           fast_filter_overlay_bytes=len(fbytes),
           auto_overlay_sha256=digest(abytes),
           fast_filter_overlay_sha256=digest(fbytes),
           hook_changes=patch_details,
           original_load_regions_unchanged=True,
           no_additional_static_ram=True,
           b288_drums_only_parallel_emulator_reference='B289 PASS 9/9; separate evidence required',
           physical_dac_deadline_proven=False,
           save_idle_reset_fixed=False)
    except (Exception,SystemExit) as e:
        import traceback
        report['status']='STOP B290: '+type(e).__name__+': '+str(e)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    return save(out,report)

if __name__=='__main__':
    raise SystemExit(run())
