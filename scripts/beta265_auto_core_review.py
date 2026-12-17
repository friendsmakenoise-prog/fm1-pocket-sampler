#!/usr/bin/env python3
"""B265 automatic musical-action CPU1 and clean footer; native review only."""
import argparse,json,re,sys,tempfile,subprocess,zipfile
from pathlib import Path
from beta2572_isolated_diagnostic_review import ROOT,BUILD,APP,HOOK,END,OVERLAY,PARENT_APP_SHA,ALIASES,locate,parent_image
from beta2541_exact_relocation_review import review,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,NEW_ELF_SHA
from beta253_lifecycle_emulator import sym,call,build_tool,sections
import stageaz_fwsc as fw
EXTRA={'bb145_irq_in':0x01c1a180,'fm1_input_scan':0x02014c76,'b251_start_review':0x0201e516,'b251_quiet':0x0201e3e0,'b251_batch':0x01c1e580,'b228_mb':0x01c1d900,'bb_audio_init':0x02000872,'flash_ok':0x01c18c3e,'attempted':0x01c1f024,'enabled':0x01c1f014,'failed':0x01c1f010}
EXTRA.update({'fm1_in': 29467152, 'bb430_page': 29461579, 'bb49_perf_open': 29461655, 'bb691_open': 29461598, 'bb690_open': 29461599, 'bb686_page': 29461600, 'bb74_fx_active': 29461908, 'bb430_seq_running': 29461848, 'bb440_countin_active': 29461836, 'bb440_recording_active': 29461574, 'bb66_recording': 29461632, 'bb40_manual_armed': 29461597, 'bb49_local_running': 29461876, 'bb65_local_active': 29461872, 'bb199_ding': 29461768, 'bb65_active_note': 29393032, 'bb55_key': 29393105, 'bb55_voice': 33682836, 'bb65_voice': 29479936, 'bb40_audio_idle': 33612696, 'bb_msfa_voice_active': 33676048, 'bb903_dirty_mask': 29461684, 'bb903_prepared': 29461916, 'bb_audio_stop': 33557040, 'bb_audio_service': 33567884})
EXTRA.update({"inflight":0x01c1f01c,"restore_pending":0x01c1f018,"sequence":0x01c1f030,"b195_live":0x01c19284,"b197_live":0x01c19008,"recovery_mode":0x01c18db8})
HOOKS=[(33672036, 'show_normal', 'b265_prepare', 'bfea8bc2'), (33664800, 'bb_audio_service', 'b265_poll', 'bfeab442'), (33680700, 'b251_quiet', 'b265_flash_quiet', 'bfea50fb'), (33557042, 'b251_quiet', 'b265_audio_quiet', '80ead5ec'), (33600790, 'bb903_text', 'b265_footer', 'bfeab3ec'), (33600812, 'bb903_text', 'b265_footer', 'bfeaa8ec'), (33600834, 'bb903_text', 'b265_footer', 'bfea9dec'), (33600854, 'bb903_text', 'b265_footer', 'bfea93ec')]
PIN={'b265_policy_host.c': 'c1a73ff91533f0f70f7ecf65544229f1d8b277be763d79e336a98338b545d735', 'b265_live.c': '56fa9209cd52f8e1d7e7615d6df35e31970b7a5c45f8293e552958cc786ad3bf', 'b265_policy.h': '9f941e44b1869c50759a7cefdd3633eccead73733a372abe1ed50a2ea2d74134'}

PREV_SHA='6a0e78d3615582370514775dea349596c007fad7e8082357ec90fa5b529edfd7'
FW_SHA='ae040acc0a3222e0813066deae38e0b6e6cf35c6e39fce41464c96975c8c2c22'
PREV_APP='ab3d917528e0387cc5dced28b566d70803e5defd0ad1716de8dfcb6a0ab95486'
PREV_ELF='9b893daacab0db6307dc401078c7c6e6216869a2f92eb1af1e7a0921583edc7a'
def checkpoint(explicit):
    paths=[explicit] if explicit else list((Path.home()/'Downloads').glob('*850*.fwsc'))+list(BUILD.rglob('*850*.fwsc'))
    for f in paths:
        if f.is_file() and not f.is_symlink() and f.stat().st_size==699956 and sha(f.read_bytes())==FW_SHA:return f.read_bytes()
    raise ValueError('exact FM850 FWSC missing; use --fm850')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('parent','candidate','b263','fm850'):ap.add_argument('--'+n,type=Path)
    a=ap.parse_args();BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B265_AUTO_CORE_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,device_access=False,fwsc_generated=False,physical_restart_proven=False,physical_runtime_power_proven=False,physical_default_activation_proven=False)
    try:
        parent=locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA)
        candidate=locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA)
        prior=locate(a.b263,'B263_FM849_DEFERRED_CORE_NATIVE_REVIEW_ONLY.zip','B263_DEFERRED_CORE_*',PREV_SHA)
        need(review(parent,candidate)['native_layout_review_pass'],'B254.1 acceptance')
        with zipfile.ZipFile(candidate) as z,zipfile.ZipFile(prior) as q:
            need(z.testzip() is None and q.testzip() is None,'archive CRC')
            raw=z.read('B254_FULL_LINK_REVIEW_ONLY.elf');sytext=z.read('symbols.txt').decode();image,geo,sy=parent_image(raw,sytext)
            need(all(sym(sytext,n)==v for n,v in EXTRA.items()),'exact aliases')
            receipt=json.loads(q.read('receipt.json'));need(receipt['guards_pass'] and not receipt['flash_approved'],'prior native receipt')
            prev=q.read('B263_DEFERRED_CORE_REVIEW_ONLY.elf');need(sha(prev)==PREV_ELF,'exact prior ELF')
            old=bytearray(image)
            for h in receipt['hook_changes']:
                at=int(h['address'],16)-APP;need(old[at:at+4].hex()==h['before'],'prior hook');old[at:at+4]=bytes.fromhex(h['after'])
            old+=b'\xff'*(OVERLAY-END)+sections(prev)['.text'];need(len(old)==202944 and sha(old)==PREV_APP,'exact FM850 composite')
            for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h'):need(q.read(n)==z.read(n),'ABI header '+n)
            for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h','b259_power.h','b259_power_host.c','runtime.c'):(out/n).write_bytes(q.read(n))
        need(sha((out/'b259_power.h').read_bytes())=='53c541fde6890a3e2d2703bb561fce46b2b698ebd1b7f962fc59606ecbe9d7a0','power sequence pin')
        f=checkpoint(a.fm850);_,parts=fw.parse(f,'FM-1_850');plain=fw.decrypt_flash(parts[0]['raw']);need(plain[0x4120:0x4120+len(old)].replace(b'FM-1_850',b'FM-1_994')==old,'FM850 package checkpoint')
        for n,h in PIN.items():
            data=(ROOT/'scripts'/n).read_bytes();need(sha(data)==h,'patch source changed '+n);(out/n).write_bytes(data)
        aliases={n:x[0] for n,x in ALIASES.items()};aliases.update(EXTRA)
        for addr,original,new,expected in HOOKS:
            at=addr-APP;need(image[at:at+4]==call(addr,aliases[original])==bytes.fromhex(expected),'hook '+new)
        flags=['-std=c11','-Wall','-Wextra','-Werror']
        def run(cmd,log):
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(out/log).write_text(p.stdout+p.stderr);need(p.returncode==0,log)
        for source,tag in [('b265_policy_host.c','policy'),('b259_power_host.c','power')]:
            host=out/('host_'+tag);run(['cc',*flags,str(out/source),'-o',str(host)],tag+'_compile.log');run([str(host)],tag+'_test.log');host.unlink()
        run(['cc',*flags,'-DB259_HOST_SYNTAX_ONLY','-fsyntax-only',str(out/'b265_live.c')],'host_overlay.log');report['host_tests_pass']=True
        names=list(dict.fromkeys(n for _,_,n,_ in HOOKS))
        ld=out/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in aliases.items())+'\nENTRY(b265_prepare)\nSECTIONS {\n .text 0x02030e30 : { '+' '.join('KEEP(*(.text.'+n+'))' for n in names)+' *(.text*) *(.rodata*) . = ALIGN(4); }\n .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }\n /DISCARD/ : { *(.comment) *(.note*) }\n}\nASSERT(SIZEOF(.forbidden)==0,"no overlay RAM allocation")\n')
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
        flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall','-Werror']
        obj=out/'overlay.o';rtobj=out/'runtime.o';linked=out/'B265_AUTO_CORE_REVIEW_ONLY.elf'
        build_tool(tc,out,'cc',*flags,'-c',out/'b265_live.c','-o',obj)
        build_tool(tc,out,'cc',*flags,'-ffreestanding','-c',out/'runtime.c','-o',rtobj)
        roots=[item for n in names for item in ('-u',n)]
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections',*roots,'-T',ld,obj,rtobj,'-o',linked)
        symbols=tc.tc('common/bin/objdump','-t',linked);(out/'overlay_symbols.txt').write_text(symbols)
        dis=tc.tc('common/bin/objdump','-d','-j','.text',linked);(out/'overlay_disassembly.txt').write_text(dis)
        (out/'overlay_sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        raw=linked.read_bytes();sec=sections(raw);code=sec['.text']
        need(sym(symbols,'b265_prepare')==OVERLAY and 0<len(code)<=16384,'overlay placement')
        need(not any(sec.get(n,b'') for n in ('.data','.sdata','.bss','.sbss','.forbidden','.ram_text')),'overlay RAM')
        for n in ('b251_start_review','bb_audio_init','bb_audio_stop','bb_audio_service','b251_quiet','b254_flash_guard','show_normal','bb903_text','b250_get_link'):
            need(re.search(r'<'+n+r'\s*:',dis),'missing external reference '+n)
        need(not re.search(r'<(?:b228_entry|b251_compute|fm1_p33_read)\s*:',dis),'unexpected direct call')
        comp=bytearray(image);changes=[]
        for addr,original,new,before in HOOKS:
            dst=sym(symbols,new);need(OVERLAY<=dst<OVERLAY+len(code),'hook target');at=addr-APP;replacement=call(addr,dst);comp[at:at+4]=replacement
            changes.append(dict(address=hex(addr),target=new,destination=hex(dst),before=before,after=replacement.hex()))
        allowed={addr-APP+i for addr,*_ in HOOKS for i in range(4)};need(all(a==b or i in allowed for i,(a,b) in enumerate(zip(image,comp))),'unexpected original change')
        comp+=b'\xff'*(OVERLAY-END)+code;gap=0x5a000-0x4120-len(comp);need(gap>=4096,'app reserve')
        report.update(guards_pass=True,status='B265 NATIVE REVIEW ONLY - DO NOT FLASH',fm850_checkpoint_verified=True,parent_elf_sha256=NEW_ELF_SHA,overlay_elf_sha256=sha(raw),overlay_text_sha256=sha(code),overlay_bytes=len(code),composite_app_sha256=sha(comp),composite_app_bytes=len(comp),app_gap_bytes=gap,original_static_ram_free=4004,original_ram_load_images_exact=True,hook_changes=changes,linked_instruction_review_pending=True)
    except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B265_FM850_AUTO_CORE_NATIVE_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.o','.elf','.ld','.json','.txt','.log'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
