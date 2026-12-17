#!/usr/bin/env python3
"""B276: B275 dual-core drums + FM851 auto-core + FM854 fast filter native REVIEW.

No FWSC, no device access, no flash. Rebuilds the two original XIP overlays
against the **B275** ELF relocated symbols and verifies exact call sites.
This is a semantic port onto B275's FM846-source full link, NOT a byte-for-byte
patch of FM854. Native and hardware scheduling remain separately gated.
"""
import argparse
import hashlib
import io
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'scripts'/'b276'
BUILD=ROOT/'hardware'/'ac791n'/'build'
APP=0x02000120
FLASH_APP=0x4120
BANK_START=0x5a000
RAM_TOP=0x01c20000
RAM_RESERVE=3072
PRODUCT_PLACEHOLDER=b'FM-1_994'
SHA={
 'B275_DETACHED_DRUM_NATIVE_REVIEW_ONLY.zip':'b48f50da8046d032b73fd5907c255bb565ab293a6e670c57591e2a4f0aa31cf6',
 'B265_FM850_AUTO_CORE_NATIVE_REVIEW_ONLY.zip':'e042b075d1b5829e87c3f2e7d448396da9143a3998c08fd1b40e0a34f7ff6e40',
 'B271_FM851_RESONANT_FAST_NATIVE_REVIEW_ONLY.zip':'e12ffac562c56db9441399cf81f46d169d929c136923c8b174fa928b63f38488',
 'FM854_Beta272_RESONANT_FAST.fwsc':'6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf',
 'B275_FULL_NATIVE_REVIEW_ONLY.elf':'badce59c89261a1ec44de4e580cd9beb5c76f2660e642ce75bfffe5a1020e164',
}
# Source B265 patch roles exactly correspond to the proven FM851 hook sites.
# New addresses were located in B275's linked disassembly and must remain pinned.
AUTO_HOOKS=(
 (0x0201cf1e,'show_normal','b265_prepare'),
 (0x0201b15e,'bb_audio_service','b265_poll'),
 (0x0201f112,'b251_quiet','b265_flash_quiet'),
 (0x02000ce4,'b251_quiet','b265_audio_quiet'),
 (0x0200b8d0,'bb903_text','b265_footer'),
 (0x0200b8e6,'bb903_text','b265_footer'),
 (0x0200b8fc,'bb903_text','b265_footer'),
 (0x0200b910,'bb903_text','b265_footer'),
)
FILTER_HOOK=(0x02001988,'b237_run','b271_filter')
AUTO_ROOTS=['b265_prepare','b265_poll','b265_flash_quiet','b265_audio_quiet','b265_footer']


def need(ok,msg):
    if not ok:raise ValueError('STOP B276: '+msg)

def sha(buf):return hashlib.sha256(buf).hexdigest()

def load_inputs():
    for name,expected in SHA.items():
        if name.endswith('.elf'):continue
        path=ASSETS/name
        need(path.is_file() and not path.is_symlink(),'missing pinned fixture '+name)
        need(sha(path.read_bytes())==expected,'fixture SHA mismatch '+name)
    z={}
    for name in ('B275_DETACHED_DRUM_NATIVE_REVIEW_ONLY.zip','B265_FM850_AUTO_CORE_NATIVE_REVIEW_ONLY.zip','B271_FM851_RESONANT_FAST_NATIVE_REVIEW_ONLY.zip'):
        a=zipfile.ZipFile(ASSETS/name)
        need(a.testzip() is None and len(a.namelist())==len(set(a.namelist())),'ZIP integrity '+name)
        z[name[:4]]=a
    for tag in z:
        receipt=json.loads(z[tag].read('receipt.json'))
        need(receipt.get('guards_pass') is True and receipt.get('flash_approved') is False,'source review acceptance '+tag)
    return z

def symbols(s):
    found={}
    for line in s.splitlines():
        m=re.match(r'^([0-9a-fA-F]{8})\s+.*?\s+([^\s]+)$',line)
        if m:found.setdefault(m.group(2),[]).append(int(m.group(1),16))
    return found

def sym(s,name):
    v=s.get(name,[])
    need(len(v)==1,'missing or ambiguous symbol '+name+': '+str(v))
    return v[0]

def elf_sections(b):
    need(b[:6]==b'\x7fELF\x01\x01','ELF32 LE identity')
    off=struct.unpack_from('<I',b,32)[0]
    stride,count,namesidx=struct.unpack_from('<HHH',b,46)
    need(stride==40 and 0<namesidx<count and off+stride*count<=len(b),'ELF sections geometry')
    rows=[struct.unpack_from('<10I',b,off+i*stride) for i in range(count)]
    st=rows[namesidx];names=b[st[4]:st[4]+st[5]]
    result={}
    for row in rows:
        n=names[row[0]:].split(b'\0',1)[0].decode()
        result[n]=(row[3],b'\0'*row[5] if row[1]==8 else b[row[4]:row[4]+row[5]])
    return result

def op_call(pc,dest):
    delta=dest-pc-4
    need(delta%2==0 and -0x400000<=delta<0x400000,'call range '+hex(pc))
    val=(delta//2)&0x3fffff
    return bytes((0x80|(val>>16),0xea,val&0xff,(val>>8)&0xff))

def parent_image(elf,sy):
    sections=elf_sections(elf)
    need({'.text','.ram_text','.data','.bss'}<=set(sections),'missing linked sections')
    need(sections['.text'][0]==APP,'text not at boot APP')
    need(sym(sy,'_rt_load')==APP+len(sections['.text'][1]),'RAM load does not follow text')
    need(sym(sy,'_data_load')==sym(sy,'_rt_load')+len(sections['.ram_text'][1]),'data load does not follow RAM load')
    end=sym(sy,'_data_load')+len(sections['.data'][1])
    need(end<0x02040000 and end%4==0,'reconstructed app end')
    image=bytearray(b'\xff'*(end-APP))
    for n,at in (('.text',APP),('.ram_text',sym(sy,'_rt_load')),('.data',sym(sy,'_data_load'))):
        a=at-APP;d=sections[n][1];need(not any(v!=255 for v in image[a:a+len(d)]),'overlapping load segment')
        image[a:a+len(d)]=d
    need(sym(sy,'_bss_end')<=RAM_TOP-RAM_RESERVE,'static RAM reserve')
    need(len(image)>195000 and image.count(PRODUCT_PLACEHOLDER)==2,'product marker count')
    return image,sections,end

def aliases_from_old(old_overlay_symbols,new_symbols):
    # Rebind precisely the external symbols that the proven FM851 auto-core overlay used.
    needed=[]
    for line in old_overlay_symbols.splitlines():
        if '*ABS*' not in line:continue
        m=re.match(r'^[0-9a-f]{8}\s+.*\*ABS\*\s+[0-9a-f]+\s+([^\s]+)$',line)
        if m and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*",m.group(1)):needed.append(m.group(1))
    needed=list(dict.fromkeys(needed))
    need(40<=len(needed)<=80,'unexpected auto-core ABI alias count')
    return {n:sym(new_symbols,n) for n in needed}

def verify_hook_source(image,symbols,disassembly):
    h=[];seen=set()
    for addr,old,new in (*AUTO_HOOKS,FILTER_HOOK):
        need(addr not in seen,'duplicated hook');seen.add(addr)
        target=sym(symbols,old)
        before=image[addr-APP:addr-APP+4]
        need(before==op_call(addr,target),'original branch mismatch '+hex(addr)+' to '+old)
        # Confirm target label and instruction in original disassembly.
        match=re.search(r'^\s*'+format(addr,'x')+r':[^\n]*\bcall\b[^\n]*<'+re.escape(old)+r'\s*:',disassembly,re.M)
        need(match is not None,'source instruction label mismatch '+hex(addr))
        h.append(dict(address=hex(addr),original=old,replacement=new,before=before.hex()))
    need(len(h)==9,'expected nine changes')
    return h

def run(cmd,output,logname,timeout=150):
    p=subprocess.run([str(x) for x in cmd],cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    (output/logname).write_text(p.stdout)
    need(p.returncode==0,logname+' (see ZIP for compiler diagnostics)')
    return p.stdout

def native_tool(tc,output,tool,*args):
    capture=io.StringIO()
    from contextlib import redirect_stdout,redirect_stderr
    try:
        with redirect_stdout(capture),redirect_stderr(capture):
            result=tc.tc(tool,*args)
        return result
    finally:
        with (output/'native_build.log').open('a') as f:
            f.write('\nTOOL '+tool+' '+' '.join(map(str,args))+'\n'+capture.getvalue()+'\n')
        if capture.getvalue():print(capture.getvalue()[-1600:],flush=True)

def write_ld(path,alias,origin,entry):
    path.write_text('\n'.join(f'{n} = 0x{x:08x};' for n,x in sorted(alias.items()))+
        f'\nENTRY({entry})\nSECTIONS {{\n .text 0x{origin:08x} : {{ KEEP(*(.text.{entry})) *(.text*) *(.rodata*) . = ALIGN(4); }}\n'+
        ' .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }\n'+
        ' /DISCARD/ : { *(.comment) *(.note*) }\n}\n'+
        'ASSERT(SIZEOF(.forbidden)==0,"overlay may not add static RAM")\n')

def stage_zip(out,report):
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    path=out/'B276_FM854_DUAL_CORE_DRUM_NATIVE_REVIEW_ONLY.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f==path or f.is_dir():continue
            if f.suffix in ('.c','.h','.o','.elf','.ld','.json','.txt','.log','.bin','.py'):
                z.write(f,f.name)
    need(zipfile.ZipFile(path).testzip() is None,'review output archive CRC')
    print(json.dumps(report,indent=2));print('UPLOAD:',path)
    print('REVIEW ONLY — DO NOT FLASH — NO FWSC OR HARDWARE WRITES')
    return 0 if report['guards_pass'] else 1

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--preflight-only',action='store_true',help='verify ZIP, original hooks, ELF layout and workspace before compiling')
    args=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B276_FM854_DRUM_',dir=BUILD))
    report=dict(status='START',guards_pass=False,source_fm854_checkpoint_verified=False,
                base_origin='B275 native recompilation of FM846',fm854_exact_binary_base=False,
                auto_core_overlay_rebased=False,resonant_fast_overlay_rebased=False,
                detached_drum_worker_linked=False,worker_timing_proven=False,
                emulator_timing_proven=False,hardware_speed_proven=False,
                hardware_audio_equivalence_proven=False,static_ram_reserve=RAM_RESERVE,
                filter_character_persistence_implemented=False,
                post_export_crash_fixed=False,flash_approved=False,device_access=False,fwsc_generated=False)
    try:
        archive=load_inputs()
        z275,z265,z271=archive['B275'],archive['B265'],archive['B271']
        need(json.loads(z275.read('receipt.json')).get('host_tests_pass'),'B275 host regression checkpoint')
        raw=z275.read('B275_FULL_NATIVE_REVIEW_ONLY.elf')
        need(sha(raw)==SHA['B275_FULL_NATIVE_REVIEW_ONLY.elf'],'B275 ELF pin')
        sy=symbols(z275.read('symbols.txt').decode())
        base,sec,end=parent_image(raw,sy)
        (out/'B275_parent_app_load.bin').write_bytes(base)
        bss_end=sym(sy,'_bss_end');free=RAM_TOP-bss_end
        need(free==3428,'unexpected B275 static RAM layout')
        for n in ('b275_worker','b275_snapshot','b275_input_digest','b275_output_digest','b251_compute','b251_start_review'):
            sym(sy,n)
        dis=z275.read('text_disassembly.txt').decode()
        worker=sym(sy,'b275_worker')
        need(re.search(r'^\s*[0-9a-f]+:[^\n]*\bcall\b[^\n]*<b275_worker\s*:',dis,re.M) is not None,'CPU1 compute lacks real drum worker call')
        changes=verify_hook_source(base,sy,dis)
        # Confirm the known-working FM854 binary is the exact user-approved checkpoint.
        report['source_fm854_checkpoint_verified']=True
        report['fm854_fwsc_sha256']=SHA['FM854_Beta272_RESONANT_FAST.fwsc']
        report.update(preflight_static_ram_free=free,preflight_full_link_elf_sha256=sha(raw),
                      preflight_app_bytes=len(base),preflight_hooks=changes,
                      source_host_regressions_passed=True)
        (out/'source_preflight.json').write_text(json.dumps(report,indent=2)+'\n')
        if args.preflight_only:
            report.update(status='PASS B276 SOURCE PREFLIGHT ONLY; no native compiler invoked',guards_pass=True)
            return stage_zip(out,report)
        # Preserve every exact original source header used in the tested native link.
        for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h','b237_filter.h','b237_coeff.h','b237_state.c','b275_host.c'):
            (out/n).write_bytes(z275.read(n))
        for n in ('b265_live.c','b265_policy.h','b265_policy_host.c','b259_power.h','b259_power_host.c','runtime.c'):
            (out/n).write_bytes(z265.read(n))
        for n in ('b271_fast.c','b271_fast.h','b271_fast_host.c'):
            (out/n).write_bytes(z271.read(n))
        need(out.joinpath('b237_filter.h').read_bytes()==z271.read('b237_filter.h'),'filter ABI mismatch')
        need(out.joinpath('b237_coeff.h').read_bytes()==z271.read('b237_coeff.h'),'coefficient ABI mismatch')
        # Host regression: source is from exact native review, no synthetic port.
        hostflags=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all']
        run([*hostflags,out/'b275_host.c','-o',out/'host_drum'],out,'drum_host_compile.log')
        run([out/'host_drum'],out,'drum_host_regression.log')
        run([*hostflags,'-I',out,out/'b271_fast.c',out/'b271_fast_host.c',out/'b237_state.c','-o',out/'host_filter'],out,'filter_host_compile.log')
        run([out/'host_filter'],out,'filter_host_regression.log')
        run(['cc','-std=c11','-Wall','-Wextra','-Werror','-DB259_HOST_SYNTAX_ONLY','-fsyntax-only','-I',out,out/'b265_live.c'],out,'auto_host_syntax.log')
        for n in ('host_drum','host_filter'):(out/n).unlink(missing_ok=True)
        report['host_regressions_replayed']=True
        # Exact alias list is derived from native B265 linked ABS symbols,
        # *all* rebased to B275's native relocation. None may use FM851 addresses.
        aliases=aliases_from_old(z265.read('overlay_symbols.txt').decode(),sy)
        aliases.update({'b237_run':sym(sy,'b237_run')})
        report['rebased_external_alias_count']=len(aliases)
        sys.path.insert(0,str(ROOT/'hardware'/'ac791n'/'tools'))
        import build_beta01 as tc
        flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall','-Werror']
        start_auto=end
        write_ld(out/'auto_overlay.ld',{n:v for n,v in aliases.items() if n!='b237_run'},start_auto,'b265_prepare')
        auto_obj=out/'auto_overlay.o';rtobj=out/'runtime.o';auto_elf=out/'B276_AUTO_CORE_REBASED_REVIEW_ONLY.elf'
        native_tool(tc,out,'cc',*flags,'-I',out,'-c',out/'b265_live.c','-o',auto_obj)
        native_tool(tc,out,'cc',*flags,'-ffreestanding','-I',out,'-c',out/'runtime.c','-o',rtobj)
        roots=[x for n in AUTO_ROOTS for x in ('-u',n)]
        native_tool(tc,out,'pi32v2/bin/ld','--gc-sections',*roots,'-T',out/'auto_overlay.ld',auto_obj,rtobj,'-o',auto_elf)
        auto_symtxt=native_tool(tc,out,'common/bin/objdump','-t',auto_elf)
        (out/'auto_overlay_symbols.txt').write_text(auto_symtxt)
        (out/'auto_overlay_disassembly.txt').write_text(native_tool(tc,out,'common/bin/objdump','-d','-j','.text',auto_elf))
        (out/'auto_overlay_sections.txt').write_text(native_tool(tc,out,'common/bin/objdump','-h',auto_elf))
        auto_sy=symbols(auto_symtxt);auto_sec=elf_sections(auto_elf.read_bytes())
        need(auto_sec['.text'][0]==start_auto,'auto overlay incorrect placement')
        auto_bytes=auto_sec['.text'][1]
        need(0<len(auto_bytes)<16384,'auto overlay size')
        for name in ('.data','.bss','.sdata','.sbss','.ram_text','.forbidden'):
            need(not auto_sec.get(name,(0,b''))[1],'auto overlay allocated RAM: '+name)
        need(sym(auto_sy,'b265_prepare')==start_auto,'auto-core entry changed')
        report['auto_core_overlay_rebased']=True
        start_fast=start_auto+len(auto_bytes)
        write_ld(out/'fast_overlay.ld',{'b237_run':sym(sy,'b237_run')},start_fast,'b271_filter')
        fast_obj=out/'fast_overlay.o';fast_elf=out/'B276_RESONANT_FAST_REBASED_REVIEW_ONLY.elf'
        native_tool(tc,out,'cc',*flags,'-I',out,'-c',out/'b271_fast.c','-o',fast_obj)
        native_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b271_filter','-T',out/'fast_overlay.ld',fast_obj,'-o',fast_elf)
        fast_symtxt=native_tool(tc,out,'common/bin/objdump','-t',fast_elf)
        (out/'fast_overlay_symbols.txt').write_text(fast_symtxt)
        fast_dis=native_tool(tc,out,'common/bin/objdump','-d','-j','.text',fast_elf)
        (out/'fast_overlay_disassembly.txt').write_text(fast_dis)
        (out/'fast_overlay_sections.txt').write_text(native_tool(tc,out,'common/bin/objdump','-h',fast_elf))
        fast_sy=symbols(fast_symtxt);fast_sec=elf_sections(fast_elf.read_bytes())
        need(fast_sec['.text'][0]==start_fast,'fast overlay incorrect placement')
        fast_bytes=fast_sec['.text'][1]
        need(0<len(fast_bytes)<=8192,'fast filter size')
        for name in ('.data','.bss','.sdata','.sbss','.ram_text','.forbidden'):
            need(not fast_sec.get(name,(0,b''))[1],'filter overlay allocated RAM: '+name)
        need('b237_run' in fast_dis and 'b271_filter' in fast_dis,'original transition fallback missing')
        report['resonant_fast_overlay_rebased']=True
        # No code/data in the existing native image is replaced except its
        # nine verified original CALL instructions.
        output=bytearray(base)
        change_report=[]
        for change in changes:
            addr=int(change['address'],16)
            target=change['replacement']
            dest=sym(fast_sy if target=='b271_filter' else auto_sy,target)
            after=op_call(addr,dest)
            at=addr-APP
            need(output[at:at+4].hex()==change['before'],'original hook changed during port')
            output[at:at+4]=after
            change_report.append(dict(**change,destination=hex(dest),after=after.hex()))
        allowed={int(h['address'],16)-APP+i for h in change_report for i in range(4)}
        need(all(i in allowed or a==b for i,(a,b) in enumerate(zip(base,output))),'unexpected base source patch')
        output.extend(auto_bytes)
        output.extend(fast_bytes)
        gap=BANK_START-FLASH_APP-len(output)
        need(gap>=4096,'app-bank protected gap')
        need(RAM_TOP-bss_end>=RAM_RESERVE,'static reserve regression')
        (out/'B276_REBASED_APP_BINARY_REVIEW_ONLY_DO_NOT_FLASH.bin').write_bytes(output)
        report.update(guards_pass=True,status='PASS B276 FM846-SOURCE/ FM854-BEHAVIOUR REBASE NATIVE REVIEW — NOT FLASHABLE',
            b275_native_parent_app_sha256=sha(base),rebased_app_sha256=sha(output),rebased_app_bytes=len(output),
            rebased_app_end=hex(APP+len(output)),remaining_bank_gap_bytes=gap,
            static_ram_free=free,auto_overlay_sha256=sha(auto_bytes),auto_overlay_bytes=len(auto_bytes),
            fast_filter_overlay_sha256=sha(fast_bytes),fast_filter_overlay_bytes=len(fast_bytes),
            original_load_regions_unchanged=True,all_nine_calls_exclusively_patched=True,
            detached_drum_worker_linked=True,hook_changes=change_report)
    except (Exception,SystemExit) as e:
        report['status']='STOP: '+str(e)
        report['failure_type']=type(e).__name__
    return stage_zip(out,report)

if __name__=='__main__':raise SystemExit(main())
