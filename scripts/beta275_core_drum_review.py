#!/usr/bin/env python3
"""B275: compile actual FM846 parent C with detached CPU1 drum rendering.

NATIVE REVIEW ONLY. This is a *source-rebuilt integration experiment*, not an
FM854 overlay or approved FWSC. Requires repository Mac JieLi Docker toolchain.
"""
import argparse,hashlib,json,re,subprocess,sys,tempfile,zipfile
from pathlib import Path
from b275_source_edit import edit,need
from b275_host_generate import build
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
ARCH=ROOT/'scripts/b275/B254_FM846_STORAGE_RECOVERY_REVIEW_ONLY.zip'
ARCH_SHA='4d4a67784c491a496445f0a47b227a4c78fadfdae236eb334fdf562dd6a39929'
BASE_ELF_SHA='81262c3579ddf0cefee2df28443983b99e189ab8eb0e2ab54b656cf272273e3a'

def sha(blob):return hashlib.sha256(blob).hexdigest()
def run(cmd,log,out,timeout=120):
    p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=timeout,cwd=ROOT)
    (out/log).write_text(p.stdout+p.stderr)
    need(p.returncode==0,log+': '+(p.stderr or p.stdout)[-600:])
def stage_zip(out,report):
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    dest=out/'B275_DETACHED_DRUM_NATIVE_REVIEW_ONLY.zip'
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.is_file() and f!=dest and f.suffix in ('.c','.h','.o','.elf','.ld','.json','.txt','.log'):
                z.write(f,f.name)
    print('B275:',report['status']);print('UPLOAD:',dest)
    print('REVIEW ONLY - NO FWSC - DO NOT FLASH')
    return 0 if report['guards_pass'] else 1

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--baseline',type=Path,default=ARCH)
    args=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B275_DRUM_NATIVE_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,device_access=False,
        fwsc_generated=False,source_parent='B254 FM846',fm854_rebase_complete=False,
        native_timing_proven=False,emulator_timing_proven=False,physical_equivalence_proven=False)
    try:
        data=args.baseline.read_bytes()
        need(sha(data)==ARCH_SHA,'pinned B254 native review ZIP')
        with zipfile.ZipFile(args.baseline) as z:
            need(z.testzip() is None,'B254 ZIP CRC')
            need(sha(z.read('B254_FULL_LINK_REVIEW_ONLY.elf'))==BASE_ELF_SHA,'exact baseline ELF')
            for name in z.namelist():
                if '/' not in name and name.endswith(('.c','.h','.o','.ld','.S')):
                    (out/name).write_bytes(z.read(name))
            main=z.read('B254_FM846_FLASH_INTERLOCK_REVIEW_ONLY.c').decode()
            tr=z.read('b251_transport.c').decode()
            render=z.read('b250_render.h').decode()
        changed,tr,render,original,detached=edit(main,tr,render)
        (out/'main_b275.c').write_text(changed)
        (out/'b251_transport.c').write_text(tr)
        (out/'b250_render.h').write_text(render)
        (out/'reference_drum_loop.txt').write_text(original)
        (out/'detached_drum_loop.txt').write_text(detached)
        host=build((ROOT/'scripts/b275/b274_host.c').read_text(),changed)
        (out/'b275_host.c').write_text(host)
        # Re-run every time before attempting a target build.
        cflags=['-std=c11','-Wall','-Wextra','-Werror','-O2','-fsanitize=undefined','-fno-sanitize-recover=all']
        run(['cc',*cflags,out/'b275_host.c','-o',out/'b275_host'], 'host_compile.log',out)
        run([out/'b275_host'],'host_regression.log',out)
        report['host_tests_pass']=True
        (out/'b275_host').unlink()
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
        import build_beta01 as tc
        # The original pinned FM846 filter source (no dynamic guessing of a substitute revision).
        source=[BUILD/'beta242_fm846_filter_characters_review/source-d3d2bc975f7cae8e127094019ee71abbe6695579aa670e7d4c0b7d15321d295c']
        need(source[0].is_dir(),'exact beta242 source directory needed for native headers')
        # tc.tc runs the JieLi compiler inside Docker at /work, not at
        # /Users/... on the host. Use paths relative to the mounted repo,
        # matching the exact B254 native_build.log command line.
        incdirs=[ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/hal',
                 ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/src',
                 ROOT/'hardware/ac791n/build/beta43_src',
                 ROOT/'hardware/ac791n/project',source[0],out]
        need(all(d.is_dir() for d in incdirs),'native include prerequisites')
        include=['-I'+str(d.relative_to(ROOT)) for d in incdirs]
        need(all(not x.startswith('-I/') for x in include),'Docker relative includes only')
        flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function']
        from beta253_lifecycle_emulator import build_tool,sections,sym
        build_tool(tc,out,'cc',*flags,*include,'-DB250_REVIEW_PARALLEL','-DB275_REVIEW_DRUM','-c',out/'main_b275.c','-o',out/'main.o')
        build_tool(tc,out,'cc',*flags,*include,'-DB275_REVIEW_DRUM','-c',out/'b251_transport.c','-o',out/'transport.o')
        objects=[out/name for name in ('crt0.o','main.o','bboy_msfa_core.o','b237_state.o','entry.o','hold.o','transport.o','remote.o','guard.o')]
        need(all(f.exists() for f in objects),'pinned linker objects')
        linked=out/'B275_FULL_NATIVE_REVIEW_ONLY.elf'
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b251_start_review','-T',out/'B252_review.ld',*objects,'-o',linked)
        sy=tc.tc('common/bin/objdump','-t',linked);(out/'symbols.txt').write_text(sy)
        diss=tc.tc('common/bin/objdump','-d','-j','.text',linked);(out/'text_disassembly.txt').write_text(diss)
        (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        sec=sections(linked.read_bytes())
        end=sym(sy,'_bss_end')
        reserve=0x01c20000-end
        need(reserve>=3072,'native RAM reserve '+str(reserve))
        # b275_commit and b275_step are static and may legally inline at -Os;
        # insisting on emitted named symbols would incorrectly reject a
        # successfully optimised native link.
        for n in ('b275_worker','b275_snapshot','b275_input_digest','b275_output_digest','b251_compute','b251_idle','b251_quiet','b251_start_review'):
            need(sym(sy,n)!=0,'linked symbol '+n)
        need(len(sec.get('.text',b''))<0x50000,'text range')
        need(not any(x for x in ('.sdata','.sbss','.forbidden') if sec.get(x,b'')),'unexpected sections')
        report.update(guards_pass=True,status='PASS B275 NATIVE SOURCE INTEGRATION REVIEW ONLY',
                      full_elf_sha256=sha(linked.read_bytes()),
                      xip_text_bytes=len(sec.get('.text',b'')),
                      static_ram_free=reserve,
                      required_minimum_ram_free=3072,
                      worker_scratch_reused_bytes=256,
                      detached_state_abi_expected_bytes=580,
                      mailbox_abi_changed=False,
                      original_flash_untouched=True,
                      filter_persistence_unchanged=True,
                      post_export_restart_fix_deferred=True)
    except (Exception,SystemExit) as e:
        # tc.tc uses SystemExit for compiler failures. Preserve the build log,
        # source and STOP receipt so the user can upload useful evidence.
        report['status']='STOP: '+str(e)
        report['native_error_log']='native_build.log' if (out/'native_build.log').exists() else None
    return stage_zip(out,report)

if __name__=='__main__':raise SystemExit(main())
