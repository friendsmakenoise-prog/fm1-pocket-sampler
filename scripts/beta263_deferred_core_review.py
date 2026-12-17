#!/usr/bin/env python3
"""B263 deferred opt-in live CPU1 overlay, exact-parent native review only."""
import argparse,json,re,sys,tempfile,subprocess,zipfile
from pathlib import Path
from beta2572_isolated_diagnostic_review import ROOT,BUILD,APP,HOOK,END,OVERLAY,PARENT_APP_SHA,ALIASES,locate,parent_image
from beta2541_exact_relocation_review import review,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,NEW_ELF_SHA
from beta253_lifecycle_emulator import sym,call,build_tool,sections
import stageaz_fwsc as fw
B259='B259_FM847_CORE_ACTIVATION_REVIEW_ONLY.zip'
B259_SHA='a523d84876ae527dc1c9953101d5a7cb41da303d11fcfcc437aa863d51bc886a'
B260_SHA='b3d4cb6056beae615a292f1e9add198cb52bb9a11f57b2178878d955abfef22c'
FM848_SHA='bd01e40cfad6e15bf3fea5e5255f1c48db0a728c51603b77fc3d6c3c43e81ed6'
B259_ELF_SHA='e1da55ca4bc664d5dffebabb323915ec5b78f2c37a8d12de04904f8b2cba2ad0'
B259_APP_SHA='046f1b6074c342a0db079a38b251aa59a8996b9955d7be87fc46d169035f9b46'
EXTRA={'bb145_irq_in':0x01c1a180,'fm1_input_scan':0x02014c76,'b251_start_review':0x0201e516,'b251_quiet':0x0201e3e0,'b251_batch':0x01c1e580,'b228_mb':0x01c1d900,'bb_audio_init':0x02000872,'flash_ok':0x01c18c3e,'attempted':0x01c1f024,'enabled':0x01c1f014,'failed':0x01c1f010}
EXTRA.update({'fm1_in': 29467152, 'bb430_page': 29461579, 'bb49_perf_open': 29461655, 'bb691_open': 29461598, 'bb690_open': 29461599, 'bb686_page': 29461600, 'bb74_fx_active': 29461908, 'bb430_seq_running': 29461848, 'bb440_countin_active': 29461836, 'bb440_recording_active': 29461574, 'bb66_recording': 29461632, 'bb40_manual_armed': 29461597, 'bb49_local_running': 29461876, 'bb65_local_active': 29461872, 'bb199_ding': 29461768, 'bb65_active_note': 29393032, 'bb55_key': 29393105, 'bb55_voice': 33682836, 'bb65_voice': 29479936, 'bb40_audio_idle': 33612696, 'bb_msfa_voice_active': 33676048, 'bb903_dirty_mask': 29461684, 'bb903_prepared': 29461916, 'bb_audio_stop': 33557040, 'bb_audio_service': 33567884})
HOOKS=[(33672036, 'show_normal', 'b263_prepare', 'bfea8bc2'), (33664800, 'bb_audio_service', 'b263_poll', 'bfeab442'), (33600580, 'bb903_text', 'b263_perf', 'bfea1ced'), (33680700, 'b251_quiet', 'b263_flash_quiet', 'bfea50fb'), (33557042, 'b251_quiet', 'b263_audio_quiet', '80ead5ec')]
PIN={'b263_live.c': '279154b08450a58cfd0e0568bdfdc14bf17d24b9b039f6c4a7d6d5f95b4271e4', 'b263_gate.h': 'e7ea579608b09968e787df699f9372af8cce4b433d98760f9373741a58d07267', 'b263_gate_host.c': '33006e3c9bc980d862ff614390ff8a543c6e3e9a391664c332598da60e56cb73'}
def checkpoint(explicit):
    paths=[explicit] if explicit else list((Path.home()/'Downloads').glob('*848*.fwsc'))+list((Path.home()/'Downloads').glob('*260*.zip'))+list(BUILD.rglob('*848*.fwsc'))+list(BUILD.rglob('*260*.zip'))
    for p in paths:
        if not p.is_file() or p.is_symlink() or p.stat().st_size>20_000_000:continue
        raw=p.read_bytes()
        if sha(raw)==FM848_SHA:return raw
        if sha(raw)==B260_SHA:
            with zipfile.ZipFile(p) as z:
                need(z.testzip() is None,'B260 CRC')
                raw=z.read('FM848_Beta260_CORE_ACTIVATION_REVIEW_ONLY_DO_NOT_FLASH.fwsc')
                need(sha(raw)==FM848_SHA,'B260 candidate hash');return raw
    raise ValueError('exact FM848 FWSC or B260 ZIP missing; use --checkpoint')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('parent','candidate','b259','checkpoint','b261','fm849'):ap.add_argument('--'+n,type=Path)
    a=ap.parse_args();BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B263_DEFERRED_CORE_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,fwsc_generated=False,device_access=False,physical_live_dsp_proven=False,physical_speedup_proven=False,physical_storage_safety_proven=False)
    try:
        parent=locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA)
        candidate=locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA)
        previous=locate(a.b259,B259,'B259_CORE_ACTIVATION_*',B259_SHA)
        need(review(parent,candidate)['native_layout_review_pass'],'B254.1 acceptance')
        with zipfile.ZipFile(candidate) as z,zipfile.ZipFile(previous) as q:
            need(z.testzip() is None and q.testzip() is None,'archive CRC')
            raw=z.read('B254_FULL_LINK_REVIEW_ONLY.elf');sytext=z.read('symbols.txt').decode()
            image,geo,sy=parent_image(raw,sytext)
            need(all(sym(sytext,n)==v for n,v in EXTRA.items()),'exact worker/UI aliases')
            before=q.read('B259_ACTIVATION_REVIEW_ONLY.elf');need(sha(before)==B259_ELF_SHA,'B259 ELF pin')
            oldcode=sections(before)['.text'];at=HOOK-APP
            old=image[:at]+call(HOOK,OVERLAY)+image[at+4:]+b'\xff'*(OVERLAY-END)+oldcode
            need(len(old)==202308 and sha(old)==B259_APP_SHA,'exact FM848 native composite')
            for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h'):
                need(q.read(n)==z.read(n),'original ABI header '+n)
            for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h','b259_power.h','b259_power_host.c','runtime.c'):(out/n).write_bytes(q.read(n))
        need(sha((out/'b259_power.h').read_bytes())=='53c541fde6890a3e2d2703bb561fce46b2b698ebd1b7f962fc59606ecbe9d7a0','unchanged B259 power sequence')
        fwsc=checkpoint(a.checkpoint);_,parts=fw.parse(fwsc,'FM-1_848');plain=fw.decrypt_flash(parts[0]['raw'])
        need(plain[0x4120:0x4120+len(old)].replace(b'FM-1_848',b'FM-1_994')==old,'installed checkpoint application')
        b261=locate(a.b261,'B261_FM848_LIVE_CORE_NATIVE_REVIEW_ONLY.zip','B261_LIVE_CORE_*','f9798a9f4cfda7aace8453a9489af581198002e74457914f66b1b41b023271a0')
        with zipfile.ZipFile(b261) as z:
            need(z.testzip() is None,'B261 archive CRC')
            prior=z.read('B261_LIVE_CORE_REVIEW_ONLY.elf');need(sha(prior)=='a38690ee245bdec4ec2124cc9787ec60f1ac35d3c1bdb9f688b8e228d97cd5df','B261 exact overlay')
            old849=bytearray(image)
            for addr,expected,replacement in ((0x0201cb64,'bfea8bc2','80ea64a1'),(0x0201cc26,'bfea241e','80eae3a2'),(0x0200b444,'bfea1ced','81ea412f')):
                off=addr-APP;need(old849[off:off+4].hex()==expected,'B261 original hook');old849[off:off+4]=bytes.fromhex(replacement)
            old849+=b'\xff'*(OVERLAY-END)+sections(prior)['.text']
            need(sha(old849)=='14b0fd2949c8bc441ab34750f5207d047e7a1d91b1661b5507957b7351d8b39d','B261 composite')
        fm849paths=[a.fm849] if a.fm849 else list((Path.home()/'Downloads').glob('*849*.fwsc'))+list(BUILD.rglob('*849*.fwsc'))
        fm849=next((f.read_bytes() for f in fm849paths if f.is_file() and not f.is_symlink() and sha(f.read_bytes())=='6053b49845e29d722dbe8df85aec9bfbfc851e1175558f0187e302deca49e342'),None)
        need(fm849 is not None,'exact FM849 FWSC missing; use --fm849')
        _,parts=fw.parse(fm849,'FM-1_849');plain=fw.decrypt_flash(parts[0]['raw'])
        need(plain[0x4120:0x4120+len(old849)].replace(b'FM-1_849',b'FM-1_994')==old849,'exact FM849 packaged composite')
        report['fm849_checkpoint_verified']=True
        need(image[0x0201cc26-APP:0x0201cc26-APP+4].hex()=='bfea241e','original boot audio init unmodified')
        for n,h in PIN.items():
            data=(ROOT/'scripts'/n).read_bytes();need(sha(data)==h,'patch source changed '+n);(out/n).write_bytes(data)
        aliases={n:x[0] for n,x in ALIASES.items()};aliases.update(EXTRA)
        for addr,original,new,expected in HOOKS:
            at=addr-APP;need(image[at:at+4]==call(addr,aliases[original])==bytes.fromhex(expected),'original hook bytes '+new)
        need(image[0x02022122-APP:0x02022122-APP+25]==b'HOLD 2-6 KEYS + SEL USER\x00','performance hint string')
        flags=['-std=c11','-Wall','-Wextra','-Werror']
        def host_run(cmd,log):
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(out/log).write_text(p.stdout+p.stderr);need(p.returncode==0,log)
        for source,tag in [('b263_gate_host.c','gate'),('b259_power_host.c','power')]:
            host=out/('host_'+tag);host_run(['cc',*flags,str(out/source),'-o',str(host)],tag+'_compile.log');host_run([str(host)],tag+'_test.log');host.unlink()
        host_run(['cc',*flags,'-DB259_HOST_SYNTAX_ONLY','-fsyntax-only',str(out/'b263_live.c')],'host_overlay.log')
        report['host_tests_pass']=True
        ld=out/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in aliases.items())+'\n'+'''ENTRY(b263_prepare)
SECTIONS {
 .text 0x02030e30 : { KEEP(*(.text.b263_prepare)) KEEP(*(.text.b263_poll)) KEEP(*(.text.b263_perf)) KEEP(*(.text.b263_flash_quiet)) KEEP(*(.text.b263_audio_quiet)) *(.text*) *(.rodata*) . = ALIGN(4); }
 .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }
 /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.forbidden)==0,"no overlay RAM allocation")
''')
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
        flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall','-Werror']
        obj=out/'overlay.o';rt=out/'runtime.o';linked=out/'B263_DEFERRED_CORE_REVIEW_ONLY.elf'
        build_tool(tc,out,'cc',*flags,'-c',out/'b263_live.c','-o',obj)
        build_tool(tc,out,'cc',*flags,'-ffreestanding','-c',out/'runtime.c','-o',rt)
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b263_prepare','-u','b263_poll','-u','b263_perf','-u','b263_flash_quiet','-u','b263_audio_quiet','-T',ld,obj,rt,'-o',linked)
        symbols=tc.tc('common/bin/objdump','-t',linked);(out/'overlay_symbols.txt').write_text(symbols)
        dis=tc.tc('common/bin/objdump','-d','-j','.text',linked);(out/'overlay_disassembly.txt').write_text(dis)
        (out/'overlay_sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        raw=linked.read_bytes();sec=sections(raw);code=sec['.text']
        need(sym(symbols,'b263_prepare')==OVERLAY and 0<len(code)<=16384,'overlay size/entry')
        need(not any(sec.get(n,b'') for n in ('.data','.sdata','.bss','.sbss','.forbidden','.ram_text')),'overlay allocates RAM')
        for n in ('b251_start_review','bb_audio_init','bb_audio_stop','bb_audio_service','b251_quiet','b254_flash_guard','show_normal','bb903_text','b250_get_link'):
            need(re.search(r'<'+n+r'\s*:',dis),'missing external reference '+n)
        need(not re.search(r'<(?:b228_entry|b251_compute|fm1_p33_read)\s*:',dis),'unexpected direct call')
        composite=bytearray(image);changes=[]
        for addr,original,new,expected in HOOKS:
            dst=sym(symbols,new);need(OVERLAY<=dst<OVERLAY+len(code),'entry outside overlay '+new)
            at=addr-APP;replacement=call(addr,dst);composite[at:at+4]=replacement
            changes.append(dict(address=hex(addr),target=new,destination=hex(dst),before=expected,after=replacement.hex()))
        allowed={addr-APP+i for addr,*_ in HOOKS for i in range(4)}
        need(all(a==b or i in allowed for i,(a,b) in enumerate(zip(image,composite))),'unexpected original application change')
        composite+=b'\xff'*(OVERLAY-END)+code
        gap=0x5a000-0x4120-len(composite);need(gap>=4096,'app reserve')
        report.update(guards_pass=True,status='NATIVE DEFERRED CORE REVIEW ONLY - DO NOT FLASH',parent_elf_sha256=NEW_ELF_SHA,checkpoint_fm848_sha256=FM848_SHA,overlay_elf_sha256=sha(raw),overlay_text_sha256=sha(code),overlay_bytes=len(code),composite_app_sha256=sha(composite),composite_app_bytes=len(composite),app_gap_bytes=gap,original_static_ram_free=4004,original_ram_load_images_exact=True,original_render_transport_exact=True,guard_quiet_call_wrapped_for_reason=True,audio_stop_quiet_call_wrapped_for_reason=True,boot_audio_init_call_exact=True,hook_changes=changes,linked_instruction_review_pending=True)
    except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B263_FM849_DEFERRED_CORE_NATIVE_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.o','.elf','.ld','.json','.txt','.log'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
