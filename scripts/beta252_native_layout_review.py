#!/usr/bin/env python3
"""B252: relink the exact B251 objects, no compilation, packaging or device I/O."""
import argparse,json,tempfile,zipfile
from pathlib import Path
from beta251_full_native_review import ROOT,BUILD,elf,locate,sha,need,edit

B251_NAME='B251_FM846_FULL_NATIVE_REVIEW_ONLY.zip'
B251_SHA='1986a9e0cad9c0da3e4183283f07eedc066048930b29640572916518371aeb25'
B242_ELF='b8a47a7c010dc66d7807f2a849880d04901c16c82465c02945804abf1dc9b845'
B251_ELF='47ba95d5a94fd59f1a9104510154bc980ff2114dca5ed8fa8a08cdfa9ac7ea60'
OBJECTS=('crt0.o','main.o','bboy_msfa_core.o','b237_state.o','entry.o','hold.o','transport.o','remote.o')
MARKERS=(b'B199 DROP TITLE UI',b'B201 BELL AND COLOUR UI',b'B203 REVERSE GATE BLACK UI',b'B205 EDITABLE PIANO ROLL',b'B207 SAVED SLICE MODES',b'B212 PHASE DIAGNOSTICS',b'B195 PACKED BANK RESTORE REVIEW',b'B197 PACKED DRUM REVIEW',b'BB89 FULL FX PROJECT RECALL 782')

def layout(s):
    s=edit(s,'        KEEP(*(.ram_text*))','''        KEEP(*main.o(.ram_text*))
        . = ALIGN(4);
        b252_parent_rt_end = .;
        KEEP(*(.ram_text*))''')
    return edit(s,'''        *(.bss*)
        *(.sbss*)
        *(COMMON)''','''        *crt0.o(.bss*)
        *main.o(.bss*)
        *bboy_msfa_core.o(.bss*)
        *b237_state.o(.bss*)
        *crt0.o(.sbss*)
        *main.o(.sbss*)
        *bboy_msfa_core.o(.sbss*)
        *b237_state.o(.sbss*)
        *(COMMON)
        . = ALIGN(4);
        b252_parent_bss_end = .;
        /* entry.o already contains 32 bytes of alignment padding. */
        *entry.o(.bss.b251_diag)
        *(.bss*)
        *(.sbss*)''')

def find_b251(path):
    candidates=[path] if path else sorted(BUILD.glob('B251_FM846_NATIVE_REVIEW_*/'+B251_NAME))+[Path.home()/'Downloads'/B251_NAME]
    for f in candidates:
        if f.is_file() and not f.is_symlink() and sha(f.read_bytes())==B251_SHA:return f
    raise ValueError('exact uploaded B251 native archive required; use --b251 PATH')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--b251',type=Path);ap.add_argument('--native',type=Path)
    a=ap.parse_args();BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B252_FM846_LAYOUT_REVIEW_',dir=BUILD))
    report=dict(flash_approved=False,device_access=False,fwsc_generated=False,physical_start_reachable=False,guards_pass=False)
    try:
        with zipfile.ZipFile(find_b251(a.b251)) as z:
            need(z.testzip() is None and len(set(z.namelist()))==len(z.namelist()),'B251 ZIP integrity')
            r=json.loads(z.read('receipt.json'))
            need(r['baseline_main_object_exact'] and not r['guards_pass'] and not r['physical_start_reachable'],'B251 receipt')
            previous=z.read('B251_FULL_LINK_REVIEW_ONLY.elf')
            need(sha(previous)==B251_ELF==r['elf_sha256'],'B251 ELF pin')
            for n,h in r['source_files'].items():need(sha(z.read(n))==h,'B251 source pin '+n)
            for n in z.namelist():
                need(Path(n).name==n and '\\' not in n,'B251 flat paths')
                if Path(n).suffix in ('.c','.h','.inc','.S','.o'):(out/n).write_bytes(z.read(n))
            (out/'B251_parent_receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with zipfile.ZipFile(locate(a.native)) as z:
            need(z.testzip() is None,'B242 ZIP CRC')
            oldelf=z.read('StageBK9_FM808_REVIEW_ONLY.elf')
            need(sha(oldelf)==B242_ELF,'B242 ELF pin')
            need(z.read('bboy_beta43.o')==(out/'baseline_check.o').read_bytes(),'B242 baseline main mismatch')
            for n in ('crt0.o','bboy_msfa_core.o','b237_state.o'):
                need(z.read(n)==(out/n).read_bytes(),'B242 shared object mismatch '+n)
        (out/'B242_PARENT_REVIEW_ONLY.elf').write_bytes(oldelf)
        (out/'B251_PARENT_REVIEW_ONLY.elf').write_bytes(previous)
        report['object_sha256']={n:sha((out/n).read_bytes()) for n in OBJECTS}
        ld=out/'B252_review.ld';ld.write_text(layout((ROOT/'hardware/ac791n/beta3/app.ld').read_text()))
        report['linker_sha256']=sha(ld.read_bytes())
        import build_beta01 as tc
        linked=out/'B252_FULL_LINK_REVIEW_ONLY.elf'
        tc.tc('pi32v2/bin/ld','--gc-sections','-u','b251_start_review','-T',ld,*[out/n for n in OBJECTS],'-o',linked)
        need(all(sha((out/n).read_bytes())==h for n,h in report['object_sha256'].items()),'input object changed')
        sy=tc.tc('common/bin/objdump','-t',linked);(out/'symbols.txt').write_text(sy)
        (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        for sec in ('.text','.ram_text'):
            (out/(sec[1:]+'_disassembly.txt')).write_text(tc.tc('common/bin/objdump','-d','-j',sec,linked))
        old,og,os,oc=elf(oldelf);new,ng,ns,nc=elf(linked.read_bytes())
        moved=list((old-new).elements());old_end=sum(og['.bss']);old_rt=sum(og['.ram_text'])
        bss_end=tc.symval(sy,'_bss_end');free=98304-(bss_end-0x01c08000)
        mb=tc.symval(sy,'b228_mb');stack=tc.symval(sy,'b228_stack');top=tc.symval(sy,'b228_stack_top');batch=tc.symval(sy,'b251_batch')
        gap=0x5a000-0x4120-(tc.symval(sy,'_data_load')+ng['.data'][1]-0x02000120)
        prefix=nc('.ram_text').startswith(oc('.ram_text'));text=nc('.text')
        checks=dict(original_ram_symbols=not moved,original_data_geometry=og['.data']==ng['.data'],
            original_bss_start=og['.bss'][0]==ng['.bss'][0],parent_bss_end=tc.symval(sy,'b252_parent_bss_end')==old_end,
            parent_ram_text_end=tc.symval(sy,'b252_parent_rt_end')==old_rt,original_ram_text_prefix_exact=prefix,
            ram_text_start=og['.ram_text'][0]==ng['.ram_text'][0],free_static_ram=free>=3072,
            app_gap=gap>=4096,fast_sram=ng['.ram_text'][1]<=24576,
            mailbox=mb==((old_end+63)&~63),stack_batch=stack==mb+128 and top-stack==3072 and batch==top and batch+2696<=bss_end,
            worker_idle=ns.get('b251_idle',(0,0,''))[2]=='.ram_text' and ns['b251_idle'][0]>=old_rt,
            worker_compute=ns.get('b251_compute',(0,0,''))[2]=='.text',
            functional_symbols=all(ns.get(n,(0,0,''))[2]=='.text' for n in ('b251_start_review','bb_fm_render','b197_usb_service','b195_usb_service','b126_usb_service','b187_checksum_usb_review','bb72_sync_service')),
            markers=all(text.count(m)==1 for m in MARKERS) and text.count(b'FM-1_994')==2)
        report.update(checks=checks,moved_original_symbols=moved,memory_geometry=[og,ng],free_static_ram_bytes=free,
            mailbox=[mb,mb+128],stack=[stack,top],batch=[batch,batch+2696],original_ram_text_prefix_exact=prefix,
            elf_sha256=sha(linked.read_bytes()),app_gap_bytes=gap,guards_pass=all(checks.values()))
        report['status']='NATIVE LINK REVIEW - DO NOT FLASH' if report['guards_pass'] else 'NATIVE GUARD STOP - DO NOT FLASH'
    except (OSError,ValueError,RuntimeError,KeyError,zipfile.BadZipFile,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B252_FM846_NATIVE_LAYOUT_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.inc','.S','.elf','.txt','.json','.o','.ld'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
