#!/usr/bin/env python3
"""Stage AU FM-1_798 read-only, single-active-copy ABC source/link candidate.
All source transformations fail closed if the previous linked source differs.
NO hardware operations, flash authority, VM writes, or binary patching on-device.
"""
from __future__ import annotations
import argparse,hashlib,json,re,shutil,sys
from pathlib import Path

POOL_START=0x5A000
SLOTS={'A':0x80000,'B':0x5A000,'C':0x6D000}
AUDIO=76800
RESERVE=16384

def need(condition,message):
    if not condition:raise ValueError('STOP Stage AU: '+message)
def sha(x):return hashlib.sha256(x).hexdigest()
def one(src,old,new,description):
    need(src.count(old)==1,description+' exact anchor count '+str(src.count(old)))
    return src.replace(old,new,1)

# Stage AO installed a validator in the derived source. Call it first; validate
# B/C only after the physical controller is ready, and before enabling routing.
BC_BOOT_CODE='''
#include "bba_slot.h"
/* Stage AU / FM-1_798: read-only boot integrity checks for two NEW dedicated
 * one-copy sound partitions. A retains its existing Stage AO validator.
 * Neither this code nor the compiled BBX1 service can erase/program storage. */
static uint8_t bbau_bc_valid[2];
static void bbau_validate_bc_boot(void)
{
    static const uint32_t bases[2]={0x0005A000u,0x0006D000u};
    uint32_t k,i,j,crc,expected,len,rate,magic,version;
    uint8_t buf[256];
    for(k=0u;k<2u;k++){
        const volatile uint8_t *h=(const volatile uint8_t*)FL_XIP(bases[k]);
        const volatile uint8_t *audio=(const volatile uint8_t*)FL_XIP(bases[k]+1024u);
        bbau_bc_valid[k]=0u;
        magic=(uint32_t)h[0]|(uint32_t)h[1]<<8|(uint32_t)h[2]<<16|(uint32_t)h[3]<<24;
        version=(uint32_t)h[4]|(uint32_t)h[5]<<8|(uint32_t)h[6]<<16|(uint32_t)h[7]<<24;
        len=(uint32_t)h[8]|(uint32_t)h[9]<<8|(uint32_t)h[10]<<16|(uint32_t)h[11]<<24;
        expected=(uint32_t)h[12]|(uint32_t)h[13]<<8|(uint32_t)h[14]<<16|(uint32_t)h[15]<<24;
        rate=(uint32_t)h[16]|(uint32_t)h[17]<<8|(uint32_t)h[18]<<16|(uint32_t)h[19]<<24;
        if(magic!=BBA_MAGIC||version!=BBA_VERSION||len!=BBA_AUDIO||rate!=BBA_SAMPLE_RATE)continue;
        crc=0u;
        for(i=0u;i<BBA_AUDIO;i+=sizeof(buf)){
            for(j=0u;j<sizeof(buf);j++)buf[j]=audio[i+j];
            crc=bba_crc32(crc,buf,sizeof(buf));
        }
        bbau_bc_valid[k]=(crc==expected)?1u:0u;
    }
}
'''

def transform(src):
    need(src.count('#include "stageat_storage_bridge.c"')==1,'Stage AT bridge missing')
    need(src.count('stageao_validate_boot();')==1,'Stage AO boot hook missing')
    need(src.count('FM1_XIP(0x00080400u)')==1,'Sample A mapped XIP pointer missing')
    need(src.count('static uint8_t bba_a_valid;')==1,'Sample A validity guard missing')
    need(src.count('FM-1_994')>=2,'expected linked compiler identity not found')
    need(src.count('#include "stagean_bbu_disabled.c"')==1,'manufacturer VM lock missing')
    need(src.count('static const bbah_phrase_ref bbah_rom_phrases[3]')==1,'Stage AH routing missing')
    # Erase old B/C EMBEDDED ARRAYS FROM THE LINKED SOURCE. It is not enough
    # to relocate binary contents: the linker must never include old copies.
    for slot in 'BC':
        pat=re.compile(r'static const uint8_t BB420_SOURCE_'+slot+r'\[BB_CHOP_BREAK_FRAMES\] = \{.*?\n\};',re.S)
        matches=list(pat.finditer(src))
        need(len(matches)==1,'precisely one embedded Sample '+slot+' declaration required')
        src=src[:matches[0].start()]+'/* Stage AU: original Sample '+slot+' moved to single active flash slot; bytes not linked. */'+src[matches[0].end():]
        old='_Static_assert(sizeof(BB420_SOURCE_'+slot+') / sizeof(BB420_SOURCE_'+slot+'[0]) == BB_CHOP_BREAK_FRAMES,\n               "Beta 4.3.2 source '+slot+' frame count");'
        new='_Static_assert(BB_CHOP_BREAK_FRAMES == 76800u, "Stage AU Sample '+slot+' length");'
        src=one(src,old,new,'remove Sample '+slot+' ROM size assertion')
        need('BB420_SOURCE_'+slot+'[' not in src,'stale Sample '+slot+' array references')
    src=one(src,'    {BB420_SOURCE_B, BB_CHOP_BREAK_FRAMES},',
                '    {(const uint8_t *)FM1_XIP(0x0005A400u), BB_CHOP_BREAK_FRAMES},','B route')
    src=one(src,'    {BB420_SOURCE_C, BB_CHOP_BREAK_FRAMES}',
                '    {(const uint8_t *)FM1_XIP(0x0006D400u), BB_CHOP_BREAK_FRAMES}','C route')
    src=one(src,'static uint8_t bba_a_valid;', 'static uint8_t bba_a_valid;\n'+BC_BOOT_CODE,
            'B/C boot validator insertion')
    src=one(src,'    if (track==0u && !bba_a_valid) return 0xFFu;',
                '    if (track==0u && !bba_a_valid) return 0xFFu;\n'
                '    if (track==1u && !bbau_bc_valid[0]) return 0xFFu;\n'
                '    if (track>=2u && !bbau_bc_valid[1]) return 0xFFu;',
            'playback validity gate')
    src=one(src,'if(flash_ok)stageao_validate_boot();',
                'if(flash_ok){stageao_validate_boot(); bbau_validate_bc_boot();}',
            'controller-ready boot validation hook')
    src=one(src,'#include "stageat_storage_bridge.c"','#include "stageau_storage_bridge.c"',
            'Stage AU locked BBX1 bridge')
    need(src.count('bbau_validate_bc_boot();')==1,'exactly one B/C boot validation call')
    need(src.count('BB420_SOURCE_B[')==0 and src.count('BB420_SOURCE_C[')==0,'old samples survived')
    return src

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'));a=p.parse_args()
    root=a.repo.resolve();hw=root/'hardware/ac791n';prj=hw/'project'
    out=hw/'build/stageau_link';out.mkdir(parents=True,exist_ok=True)
    parent=hw/'build/stageat_link'
    need((parent/'StageAT_Link_Report.json').is_file() and (parent/'bboy_beta43.c').is_file(),
         'successful Stage AT Mac compiler inputs missing')
    need(json.loads((parent/'StageAT_Link_Report.json').read_text())['result']=='LINK SUCCESS — REVIEW ONLY',
         'Stage AT linker did not pass')
    source=(parent/'bboy_beta43.c').read_text()
    # Stage AT linked source is a single authoritative chain; this script
    # never mutates it or changes original historical builders.
    bridge=(prj/'stageau_storage_bridge.c').read_text()
    need('#define STAGEAU_WRITE_GATE 0u' in bridge and 'write_authorised=0u' in bridge,
         'hard write lock missing')
    need('BBX1-ABC-ONECOPY-AU-798-WRITE-LOCKED' in bridge,'bridge marker missing')
    src=transform(source)
    (out/'bboy_beta43.c').write_text(src)
    shutil.copyfile(prj/'stageau_storage_bridge.c',out/'stageau_storage_bridge.c')
    shutil.copyfile(parent/'stagean_bbu_disabled.c',out/'stagean_bbu_disabled.c')
    gen=hw/'build/beta43_src';hal=hw/'.deps/sloop-fm1/firmware/hal';srcdir=hw/'.deps/sloop-fm1/firmware/src'
    need((gen/'bboy_msfa_core.c').is_file() and (hw/'beta3/app.ld').is_file(),
         'historical JieLi linker inputs missing')
    sys.path.insert(0,str(hw/'tools'));import build_beta01 as base
    flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
      '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
      '-I'+str(gen.relative_to(root)),'-I'+str(prj.relative_to(root)),'-I'+str(out.relative_to(root))]
    try:
        base.tc('cc','-c',hw/'.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
        for f,n in [(gen/'bboy_msfa_core.c','bboy_msfa_core'),(out/'bboy_beta43.c','bboy_beta43'),
                    (prj/'bba_slot.c','bba_slot'),(prj/'bba_bbx1.c','bba_bbx1')]:
            base.tc('cc',*flags,'-c',f,'-o',out/(n+'.o'))
        elf=out/'StageAU_FM798_REVIEW_ONLY.elf'
        base.tc('pi32v2/bin/ld','--gc-sections','-T',hw/'beta3/app.ld',
            out/'crt0.o',out/'bboy_beta43.o',out/'bboy_msfa_core.o',
            out/'bba_slot.o',out/'bba_bbx1.o','-o',elf)
        sym=base.tc('common/bin/objdump','-t',elf)
        for name in ('text','ram_text','data'):
            base.tc('common/bin/objcopy','-O','binary','-j','.'+name,elf,out/(name+'.bin'))
        image=bytearray((out/'text.bin').read_bytes())
        for section,symbol in [('ram_text','_rt_load'),('data','_data_load')]:
            part=(out/(section+'.bin')).read_bytes()
            if part:
                gap=base.symval(sym,symbol)-base.APP_XIP-len(image)
                need(gap>=0,'section overlap '+section)
                image+=b'\xff'*gap+part
        image+=b'\xff'*(-len(image)%4)
        ram=base.symval(sym,'_bss_end')-base.RAM_ORIGIN
        fast=base.symval(sym,'_rt_end')-base.symval(sym,'_rt_start')
        need(image[:4]==bytes.fromhex('04818000'),'wrong boot stub')
        # Keep exactly 16 KiB from end of cfg to first dedicated sample sector.
        need(len(image)+0x4120+383+RESERVE<=POOL_START,'application/cfg trespasses one-copy pool or 16KiB guard')
        need(ram<=98304 and fast<=24576,'RAM or fast RAM overflow')
        need(bytes(image).count(b'FM-1_994')==2,'compiled FM-1_994 identity count incorrect')
        need(bytes(image).count(b'BBX1-ABC-ONECOPY-AU-798-WRITE-LOCKED')==1,
             'linked AU write-lock marker absent')
        report={'result':'LINK SUCCESS — REVIEW ONLY','identity':'FM-1_798',
          'app_bytes':len(image),'app_sha256':sha(image),'elf_sha256':sha(elf.read_bytes()),
          'app_budget_with_16KiB_reserve':POOL_START-0x4120-383-RESERVE,
          'ram_data_bss':ram,'fast_ram':fast,'sample_copies_in_application':0,
          'physical_slots':{k:hex(v) for k,v in SLOTS.items()},
          'boot_validation':'A existing Stage AO; B/C new full-XIP CRC and audio gates',
          'firmware_write_gate':'LOCKED COMPILED 0','hardware_approval':False}
        (out/'StageAU_FM798_APP_REVIEW_ONLY.bin').write_bytes(image)
        (out/'StageAU_Link_Report.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report,indent=2))
    except BaseException as e:
        (out/'StageAU_Link_Report.json').write_text(json.dumps({'result':'STOP','reason':str(e),'hardware_approval':False},indent=2)+'\n')
        raise
if __name__=='__main__':main()
