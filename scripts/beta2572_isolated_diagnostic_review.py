#!/usr/bin/env python3
"""B257.2 exact-parent isolated diagnostic native overlay. REVIEW ONLY."""
import argparse,json,re,subprocess,sys,tempfile,zipfile
from pathlib import Path
from beta2541_exact_relocation_review import review,elf,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,NEW_ELF_SHA
from beta253_lifecycle_emulator import sym,call,build_tool
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
REJECTED='B257_FM846_PHYSICAL_DIAGNOSTIC_REVIEW_ONLY.zip'
REJECTED_SHA='d3f0c750d8cfb6bbd8e38fd272f44571806a2586ac95fb762046485653de24bf'
REJECTED_ELF='5f7bfa13386135fc464a68d2068a023e6059372b37c13edffaba35bfb0c051f4'
DIAG_SHA='4a0172b97d8a9eac96f1114b16a016ef47d06da0730d05572c9ea6a163626b89'
APP=0x02000120
HOOK=0x0201cb64
END=0x02030e2c
OVERLAY=0x02030e30
PARENT_APP_SHA='84d9fe85dc6ebfb444a13a4562f10e0ff2df6426e20d6a976d0ba6ae944998ac'
ALIASES={
    'bb145_t5_running':(29462200,4,'.bss'),
    'bb_audio_started':(29461559,1,'.bss'),
    'bb903_strip':(29401684,15360,'.bss'),
    'fm1__p33_op':(33554960,72,'.text'),
    'b250_audio_fault':(33556890,24,'.text'),
    'b250_get_link':(33678580,34,'.text'),
    'b254_flash_guard':(33680698,22,'.text'),
    'bb903_text':(33590912,138,'.text'),
    'lcd_blit':(33612668,28,'.text'),
    'lcd_sync':(33572508,40,'.text'),
    'show_normal':(33640574,82,'.text')
}
OBJECTS=('crt0.o','bboy_msfa_core.o','b237_state.o','entry.o','hold.o','transport.o','remote.o','guard.o')
def locate(path,name,prefix,digest):
    paths=[path] if path else sorted(BUILD.glob(prefix+'/'+name))+sorted((Path.home()/'Downloads').glob(name.removesuffix('.zip')+'*.zip'))
    for p in paths:
        if p.is_file() and not p.is_symlink() and sha(p.read_bytes())==digest:return p
    raise ValueError('exact archive required: '+name)
def parent_image(raw,symbols):
    sections,geo,sy,mem=elf(raw)
    need(sha(raw)==NEW_ELF_SHA,'B254 ELF pin')
    need(all(sy[n]==x and sym(symbols,n)==x[0] for n,x in ALIASES.items()),'exact original diagnostic ABI symbols')
    need(geo['.ram_text']==(0x01c00000,10788) and geo['.data']==(0x01c08000,480),'original RAM geometry')
    image=bytearray(b'\xff'*(END-APP));last=APP
    for n,k in (('.text','_start'),('.ram_text','_rt_load'),('.data','_data_load')):
        a=sym(symbols,k);d=sections[n];need(last<=a and a+len(d)<=END,'load section bounds')
        image[a-APP:a-APP+len(d)]=d;last=a+len(d)
    need(last==END and sha(image)==PARENT_APP_SHA,'exact reconstructed B254 app')
    need(image[HOOK-APP:HOOK-APP+4]==call(HOOK,sy['show_normal'][0])==bytes.fromhex('bfea8bc2'),'original show_normal call')
    cstart=sy['fm1_cstart'];need(cstart[0]<=HOOK<cstart[0]+cstart[1],'hook inside original startup')
    return bytes(image),geo,sy
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--parent',type=Path);ap.add_argument('--candidate',type=Path);ap.add_argument('--rejected',type=Path);a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B2572_ISOLATED_DIAGNOSTIC_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,fwsc_generated=False,raw_app_exported=False,device_access=False,physical_start_reachable=False,physical_power_proven=False,physical_irq_safety_proven=False,physical_watchdog_proven=False)
    try:
        parent=locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA)
        candidate=locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA)
        rejected=locate(a.rejected,REJECTED,'B257_PHYSICAL_DIAGNOSTIC_*',REJECTED_SHA)
        need(review(parent,candidate)['native_layout_review_pass'],'B254.1 acceptance')
        with zipfile.ZipFile(candidate) as z,zipfile.ZipFile(rejected) as q:
            need(z.testzip() is None and q.testzip() is None,'archive integrity')
            receipt=json.loads(q.read('receipt.json'))
            need(not receipt['guards_pass'] and receipt['baseline_main_object_exact'] and not receipt['physical_start_reachable'],'rejected native evidence')
            need(sha(q.read('B257_DIAGNOSTIC_REVIEW_ONLY.elf'))==REJECTED_ELF,'rejected ELF pin')
            need(q.read('b257_baseline_check.o')==z.read('main.o') and all(q.read(n)==z.read(n) for n in OBJECTS),'baseline object reproduction')
            diag=q.read('b257_diagnostic.inc');need(sha(diag)==DIAG_SHA,'reviewed diagnostic source pin')
            raw=z.read('B254_FULL_LINK_REVIEW_ONLY.elf');sytext=z.read('symbols.txt').decode()
        image,geo,sy=parent_image(raw,sytext)
        report.update(parent_elf_sha256=NEW_ELF_SHA,parent_app_sha256=PARENT_APP_SHA,rejected_zip_sha256=REJECTED_SHA,
                      original_ram_geometry=geo,original_static_ram_free=4004,original_main_recompiled=False,
                      hook_address=hex(HOOK),overlay_address=hex(OVERLAY),aliases=ALIASES)
        corrected=ROOT/'scripts/b2572_diagnostic.inc'
        need(sha(corrected.read_bytes())=='3367b2ecbae21e7ddf70d6066fac81ca789781c2bd1306ed2f231714ae0d35fd','corrected diagnostic pin')
        (out/'b2572_diagnostic.inc').write_bytes(corrected.read_bytes())
        source=ROOT/'scripts/b2572_isolated_diagnostic.c'
        need(source.read_bytes()==subprocess.check_output(['git','show','HEAD:scripts/b2572_isolated_diagnostic.c'],cwd=ROOT),'overlay working tree drift')
        need(sha(source.read_bytes())=='4b98bc7a3342be301b9b532deadf5067ca59bf11797332b92578a9f668a2d42f','corrected ABI shim pin')
        c=out/source.name;c.write_bytes(source.read_bytes())
        runtime=ROOT/'scripts/b253_overlay_runtime.c';need(sha(runtime.read_bytes())=='b62eb0723bc10de518c2ff55fc5a5a7f992efd9b623bcef5f8184412a486a3f5','runtime pin')
        rt=out/'runtime.c';rt.write_bytes(runtime.read_bytes())
        host=subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-fsyntax-only',str(c)],capture_output=True,text=True,timeout=60)
        (out/'host_syntax.log').write_text(host.stdout+host.stderr);need(host.returncode==0,'host syntax check')
        ld=out/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{x[0]:08x};' for n,x in ALIASES.items())+'\n'+'''ENTRY(b2572_entry)
SECTIONS {
 .text 0x02030e30 : { KEEP(*(.text.b2572_entry)) *(.text*) *(.rodata*) . = ALIGN(4); }
 .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }
 /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.forbidden) == 0, "overlay must not allocate data/bss")
''')
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
        flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall','-Werror']
        obj=out/'overlay.o';rtobj=out/'runtime.o';linked=out/'B2572_ISOLATED_DIAGNOSTIC_REVIEW_ONLY.elf'
        build_tool(tc,out,'cc',*flags,'-c',c,'-o',obj)
        build_tool(tc,out,'cc',*flags,'-ffreestanding','-c',rt,'-o',rtobj)
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b2572_entry','-T',ld,obj,rtobj,'-o',linked)
        symbols=tc.tc('common/bin/objdump','-t',linked);(out/'overlay_symbols.txt').write_text(symbols)
        dis=tc.tc('common/bin/objdump','-d','-j','.text',linked);(out/'overlay_disassembly.txt').write_text(dis)
        (out/'overlay_sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        # Overlay ELF has no .ram_text, .data or .bss; parse directly.
        from beta253_lifecycle_emulator import sections
        raw=linked.read_bytes();sec=sections(raw);text=sec['.text']
        need(sym(symbols,'b2572_entry')==OVERLAY and 0<len(text)<=8192,'entry/overlay size')
        need(not any(sec.get(n,b'') for n in ('.data','.sdata','.bss','.sbss','.forbidden','.ram_text')),'no allocated overlay RAM sections')
        need(text.count(b'B-BOY B257.2')==1,'diagnostic marker')
        # A single original call changes; all original application bytes, RAM
        # load images and .data are retained exactly outside those four bytes.
        patched=bytearray(image);before=patched[HOOK-APP:HOOK-APP+4].hex()
        replacement=call(HOOK,OVERLAY);patched[HOOK-APP:HOOK-APP+4]=replacement
        need(patched[:HOOK-APP]==image[:HOOK-APP] and patched[HOOK-APP+4:]==image[HOOK-APP+4:],'only one call-site change')
        patched+=b'\xff'*(OVERLAY-END)+text
        gap=0x5a000-0x4120-len(patched);need(gap>=4096,'app resource gap')
        # Verify actual diagnostic and original normal screen are reachable
        # through the wrapper. Review the exact full disassembly separately.
        need(re.search(r'<b257_diagnostic\s*:',dis) and re.search(r'<show_normal\s*:',dis),'diagnostic and original screen references')
        for n in ('b254_flash_guard','b250_audio_fault','bb903_text','lcd_blit','lcd_sync','fm1__p33_op'):
            need(re.search(r'<'+n+r'\s*:',dis),'missing diagnostic linked reference '+n)
        need(not re.search(r'<(?:b251_start_review|b228_entry|b251_compute|fm1_p33_read)\s*:',dis),'unexpected release/compute reference')
        report.update(diagnostic_abi_review_pending=True,guards_pass=True,status='EXACT PARENT + ISOLATED DIAGNOSTIC NATIVE REVIEW - DO NOT FLASH',
                      overlay_elf_sha256=sha(raw),overlay_text_sha256=sha(text),overlay_bytes=len(text),
                      composite_app_sha256=sha(patched),composite_app_bytes=len(patched),app_gap_bytes=gap,
                      original_hook_bytes=before,replacement_hook_bytes=replacement.hex(),original_app_unchanged_except_hook=True,
                      original_ram_load_images_exact=True,original_static_ram_symbols_unchanged=True,original_static_ram_free=4004)
        # Neither a raw composite image nor an FWSC is written or exported.
    except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B2572_FM846_ISOLATED_DIAGNOSTIC_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.inc','.o','.elf','.ld','.json','.txt','.log'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
