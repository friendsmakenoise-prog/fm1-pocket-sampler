#!/usr/bin/env python3
"""Full FM846 native LINK REVIEW ONLY. CPU1 release symbol retained but
unreachable from normal boot, UI or USB. No package generation/device I/O."""
import argparse,hashlib,json,re,struct,sys,tempfile,zipfile
from collections import Counter
from pathlib import Path
from beta250_source import transform as seam,ZIP,SOURCE,MAIN
from beta248_dx7_emulator import sources,NAMES
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
PROJECT=ROOT/'hardware/ac791n/project'
PARENT=BUILD/'beta242_fm846_filter_characters_review'
NAME='Beta242_FM846_FILTER_CHARACTERS_Native_REVIEW_ONLY_DO_NOT_FLASH.zip'
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def edit(s,a,b):
    need(s.count(a)==1,'source anchor '+a[:80])
    return s.replace(a,b,1)
def transform(s):
    c=seam(s)
    # Default path is the exact old voice loop, not a seven-pointer adapter.
    c=edit(c,'#ifdef B250_REVIEW_PARALLEL\n        bb_msfa_voice_t *v250',
        '#ifdef B250_REVIEW_PARALLEL\n        b250_link *active251=b250_get_link();\n        if(active251){\n        bb_msfa_voice_t *v250')
    c=edit(c,'if(b250_render(b250_get_link(),v250,o250)==B250_FATAL)b250_audio_fault();\n#else',
        'if(b250_render(active251,v250,o250)==B250_FATAL)b250_audio_fault();\n        }else\n#endif\n        {')
    c=edit(c,'else for(i=0u;i<BB_MSFA_N;i++)bb65_block[i]=0;\n#endif',
        'else for(i=0u;i<BB_MSFA_N;i++)bb65_block[i]=0;\n        }')
    c=edit(c,'extern b250_link *b250_get_link(void);',
        'extern b250_link *b250_get_link(void);\nextern int b251_quiet(void),b228_hold(void);\nextern void b251_begin_half(uint32_t);')
    c=edit(c,'static __attribute__((noinline,used)) void bb_audio_stop(void)\n{\n    uint32_t i;',
        '''#ifdef B250_REVIEW_PARALLEL
void __attribute__((noreturn,noinline)) b250_audio_fault(void)
{
    BB_ALNK_CON0 &= ~0x800u;
    bb_audio_started=0;
    /* Fail closed: no flash/USB or audio after unproven worker retirement.
       Existing armed watchdog is not fed. No new physical recovery claim. */
    for(;;)__asm__ volatile("csync" ::: "memory");
}
#endif
static __attribute__((noinline,used)) void bb_audio_stop(void)
{
    uint32_t i;
#ifdef B250_REVIEW_PARALLEL
    if(!b251_quiet())b250_audio_fault();
#endif''')
    c=edit(c,'half = bb_audio_free_half(); t0 = fm1_ticks();\n    bb_fm_render',
        'half = bb_audio_free_half(); t0 = fm1_ticks();\n#ifdef B250_REVIEW_PARALLEL\n    b251_begin_half(t0);\n#endif\n    bb_fm_render')
    c=edit(c,'    fm1_wdt_arm(0x0Du);\n\n    for (d=_bss_start;',
        '    fm1_wdt_arm(0x0Du);\n#ifdef B250_REVIEW_PARALLEL\n    if(!b228_hold())b250_audio_fault(); /* no BSS initialization until hold ACK */\n#endif\n\n    for (d=_bss_start;')
    need('b251_start_review' not in c,'normal app must not call start')
    need(sha(c.encode())=='0e3db84c2d37fd04ef718daafec9bd38959840d06d68bb4b9e705d266dfb1d9a','integrated source pin')
    return c

def elf(raw):
    need(raw[:6]==b'\x7fELF\x01\x01','ELF32 little endian')
    off=struct.unpack_from('<I',raw,32)[0];size,count,idx=struct.unpack_from('<HHH',raw,46)
    need(size==40 and 0<idx<count and off+size*count<=len(raw),'ELF section geometry')
    rows=[struct.unpack_from('<10I',raw,off+i*size) for i in range(count)]
    st=rows[idx];strings=raw[st[4]:st[4]+st[5]]
    names=[strings[x[0]:].split(b'\0',1)[0].decode() for x in rows]
    def contents(n):
        h=rows[names.index(n)];return raw[h[4]:h[4]+h[5]]
    sy=rows[names.index('.symtab')];st=rows[sy[6]];strings=raw[st[4]:st[4]+st[5]]
    mem=Counter();symbols={}
    for n,v,z,info,other,k in struct.iter_unpack('<IIIBBH',contents('.symtab')):
        name=strings[n:].split(b'\0',1)[0].decode()
        if not name or k>=len(rows):continue
        sec=names[k];symbols[name]=(v,z,sec)
        if sec not in ('.data','.bss') or (info&15)==3 or name=='_bss_end':continue
        if (info>>4)==0 and re.fullmatch(r'\.L_MergedGlobals\.\d+',name):name='.L_MergedGlobals.<local>'
        mem[(name,v,z,sec)]+=1
    geo={n:(rows[names.index(n)][3],rows[names.index(n)][5]) for n in ('.text','.ram_text','.data','.bss')}
    return mem,geo,symbols,contents

def locate(path):
    paths=[path] if path else sorted(PARENT.glob('source-*/'+NAME))+[Path.home()/'Downloads'/NAME]
    for f in paths:
        if f.is_file() and not f.is_symlink() and sha(f.read_bytes())==ZIP:return f
    raise ValueError('exact B242 native archive required')

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--native',type=Path);ap.add_argument('--source-only',action='store_true');a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B251_FM846_NATIVE_REVIEW_',dir=BUILD))
    report={'flash_approved':False,'device_access':False,'fwsc_generated':False,'physical_start_reachable':False,'guards_pass':False}
    try:
        parent=locate(a.native)
        with zipfile.ZipFile(parent) as z:
            need(z.testzip() is None,'parent ZIP CRC')
            receipt=json.loads(z.read('B242_Native_Review.json'));need(receipt['guards_pass'],'parent guard')
            files={n:z.read(n) for n in z.namelist() if n.endswith(('.h','.inc','.c','.o','.elf','.bin'))}
        for n,d in files.items():
            need('/' not in n and '\\' not in n,'unexpected parent path')
        oldelf=files['StageBK9_FM808_REVIEW_ONLY.elf']
        need(sha(oldelf)=='b8a47a7c010dc66d7807f2a849880d04901c16c82465c02945804abf1dc9b845','parent ELF pin')
        need(sha(files[SOURCE])==MAIN,'parent main pin')
        for n,h in receipt['includes'].items():need(sha(files[n])==h,'parent include '+n)
        for n,h in {'crt0.o':'a038b72c3bb98101faba65f7c6df989838f2fd104ff4f8af645b61274b4a2a8c','bboy_beta43.o':'264fac7c290ad0f5f85ca92fa62d8f513095b55b92391895fa6586f878c1eedb','bboy_msfa_core.o':'fab5095614ded891827615646ac44c14fb67e7691d543b88dba63aed88fb0a19','b237_state.o':'9108680bde2d4b6c3caf797f388a3898cce9701d77e33cd98235716c5ea7b8b8'}.items():
            need(sha(files[n])==h,'parent object '+n)
        for n,d in files.items():
            if n.endswith(('.c','.h','.inc')) or n in ('crt0.o','bboy_msfa_core.o','b237_state.o'):(out/n).write_bytes(d)
        sources(parent,out) # pinned B248 private scratch transform
        src=out/'B251_FM846_FULL_LINK_REVIEW_ONLY_DO_NOT_FLASH.c';src.write_text(transform(files[SOURCE].decode()))
        for n in ('b250_render.h','b247_protocol.h','b251_transport.c','b251_entry.S'):
            (out/n).write_bytes((PROJECT/n).read_bytes())
        for n,h in {'b229_core1_boot.c':'ab5d3ee55f86986fb63339bf20bbb1f7aa578097fcec8c56b9ee5f166c54a17a','b228_selftest_math.h':'eaa23764456eb4a8b5a523a2c5893198abd0bcff002377a34f9cfebcaaa30d99'}.items():
            d=(PROJECT/n).read_bytes();need(sha(d)==h,'B229 dependency '+n);(out/n).write_bytes(d)
        report['source_sha256']=sha(src.read_bytes())
        report['source_files']={f.name:sha(f.read_bytes()) for f in out.iterdir() if f.suffix in ('.c','.h','.inc','.S')}
        report['status']='SOURCE ONLY - DO NOT FLASH'
        if not a.source_only:
            import build_beta01 as tc
            # Recompile original main from EXACT original local B242 build dir,
            # proving unarchived generated includes/HAL/toolchain have not drifted.
            parents=[d for d in sorted(PARENT.glob('source-*')) if (d/SOURCE).is_file() and sha((d/SOURCE).read_bytes())==MAIN and (d/'bboy_beta43.o').is_file() and sha((d/'bboy_beta43.o').read_bytes())==sha(files['bboy_beta43.o'])]
            need(len(parents)>=1,'original B242 native source directory required')
            local=parents[0]
            hal=ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/hal';sd=hal.parent/'src';gen=BUILD/'beta43_src'
            flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function']
            inc=['-I'+str(d.relative_to(ROOT)) for d in (hal,sd,gen,PROJECT,local)]
            tc.tc('cc',*flags,*inc,'-c',local/SOURCE,'-o',out/'baseline_check.o')
            need((out/'baseline_check.o').read_bytes()==files['bboy_beta43.o'],'original main object reproduction differs; do not relax')
            report['baseline_main_object_exact']=True
            tc.tc('cc',*flags,*inc,'-DB250_REVIEW_PARALLEL','-c',src,'-o',out/'main.o')
            tc.tc('cc',*flags,'-fdata-sections',*['-D'+n+'=b251_unused_'+n for n in NAMES],'-c',out/'private.c','-o',out/'remote.o')
            tc.tc('cc',*flags,'-c',out/'b251_transport.c','-o',out/'transport.o')
            tc.tc('cc',*flags,'-Db228_worker=b251_unused_old_worker','-Db228_selftest=b251_unused_old_selftest','-c',out/'b229_core1_boot.c','-o',out/'hold.o')
            tc.tc('cc','-c',out/'b251_entry.S','-o',out/'entry.o')
            linked=out/'B251_FULL_LINK_REVIEW_ONLY.elf'
            tc.tc('pi32v2/bin/ld','--gc-sections','-u','b251_start_review','-T',ROOT/'hardware/ac791n/beta3/app.ld',*[out/n for n in ('crt0.o','main.o','bboy_msfa_core.o','b237_state.o','entry.o','hold.o','transport.o','remote.o')],'-o',linked)
            sy=tc.tc('common/bin/objdump','-t',linked);(out/'symbols.txt').write_text(sy)
            (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
            for sec in ('.text','.ram_text'):
                (out/(sec[1:]+'_disassembly.txt')).write_text(tc.tc('common/bin/objdump','-d','-j',sec,linked))
            old,og,os,oc=elf(oldelf);new,ng,ns,nc=elf(linked.read_bytes())
            moved=list((old-new).elements())
            report['moved_original_symbols']=moved;report['memory_geometry']=[og,ng]
            free=98304-(tc.symval(sy,'_bss_end')-0x01c08000)
            mb=tc.symval(sy,'b228_mb');stack=tc.symval(sy,'b228_stack');top=tc.symval(sy,'b228_stack_top');batch=tc.symval(sy,'b251_batch')
            report.update(free_static_ram_bytes=free,mailbox=[mb,mb+128],stack=[stack,top],batch=[batch,batch+2696],
                original_ram_text_prefix_exact=nc('.ram_text').startswith(oc('.ram_text')),elf_sha256=sha(linked.read_bytes()))
            # No FWSC or raw app generated. Check image extent from actual ELF LMAs.
            end=tc.symval(sy,'_data_load')+ng['.data'][1]
            gap=0x5a000-0x4120-(end-0x02000120)
            report['app_gap_bytes']=gap
            text=nc('.text')
            markers=(b'B199 DROP TITLE UI',b'B201 BELL AND COLOUR UI',b'B203 REVERSE GATE BLACK UI',b'B205 EDITABLE PIANO ROLL',b'B207 SAVED SLICE MODES',b'B212 PHASE DIAGNOSTICS',b'B195 PACKED BANK RESTORE REVIEW',b'B197 PACKED DRUM REVIEW',b'BB89 FULL FX PROJECT RECALL 782')
            ok=(not moved and og['.data']==ng['.data'] and og['.bss'][0]==ng['.bss'][0] and
                free>=3072 and gap>=4096 and ng['.ram_text'][1]<=24576 and report['original_ram_text_prefix_exact'] and
                mb%64==0 and mb>=sum(og['.bss']) and stack==mb+128 and top-stack==3072 and batch==top and batch+2696<=tc.symval(sy,'_bss_end') and
                ns.get('b251_idle',(0,0,''))[2]=='.ram_text' and ns.get('b251_compute',(0,0,''))[2]=='.text' and
                all(ns.get(n,(0,0,''))[2]=='.text' for n in ('b251_start_review','bb_fm_render','b197_usb_service','b195_usb_service','b126_usb_service','b187_checksum_usb_review','bb72_sync_service')) and
                all(text.count(m)==1 for m in markers) and text.count(b'FM-1_994')==2)
            report['guards_pass']=bool(ok)
            report['status']='NATIVE LINK REVIEW - DO NOT FLASH' if ok else 'NATIVE GUARD STOP - DO NOT FLASH'
    except (OSError,ValueError,RuntimeError,KeyError,zipfile.BadZipFile,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B251_FM846_FULL_NATIVE_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.inc','.S','.elf','.txt','.json','.o'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(report['status'].startswith('STOP') or (not a.source_only and not report['guards_pass']))
if __name__=='__main__':raise SystemExit(main())
