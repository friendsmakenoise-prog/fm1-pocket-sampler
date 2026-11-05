#!/usr/bin/env python3
"""FM812 combined DX7+Bass NOR-only firmware review candidate.

Extend the exact hardware-proven FM811 parent, via the existing pinned DX7
ROM-removal transform. Reuse its already-owned physical 8192-byte BK11 region:
- legacy BK11 (FF tail) remains DX7-readable but Bass is SILENT;
- BK11+BBS1 contains 50 DX7 voices AND 10 Bass VCED voices.
No new NOR allocation. Native host linker + safe FWSC review packaging only.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
OUT=Path('hardware/ac791n/build/beta123_dx7_bass_nor')
SRC='BBOY_Beta_1_2_3_FM812_DX7_BASS_NOR_ONLY_SOURCE_ONLY.c'
INCLUDE='Beta123_BK11B_DX7_BASS_VALIDATOR.c'
FIRMWARE='BBOY_Beta_1_2_3_FM-1_812_DX7_BASS_NOR_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
MARK='B123-FM812-DX7-BASS-NOR-ONLY-BBS1-VALIDATED'
BASE_SOURCE='65266c4c7d6848cc74ddd466b459a75d687ebd9da593fda6f13985565df1d917'
DX7_BANK_SHA='c874f8f1f38fe807d13ed117baaf29e3098732747cc14d05f6a06b8f15cb7d15'
BK11_SRC_SHA='69e6559cf6a1f1d72e74f23c65f5c67e389372c725559494864dae9b767b7a2d'
BASE_APP=346992

class Stop(RuntimeError):pass

def need(ok,reason):
    if not ok:raise Stop('STOP FM812/Bass: '+reason)

def sha(data):
    if isinstance(data,str):data=data.encode('utf-8')
    return hashlib.sha256(data).hexdigest()

def replace1(source, old, new, reason):
    need(source.count(old)==1,reason+': expected exact unique anchor')
    return source.replace(old,new,1)

def function(source,header):
    """Exact C function extent; no optimistic regex over nested case blocks."""
    need(source.count(header)==1,'Bass function signature changed')
    at=source.index(header)
    start=source.index('{',at+len(header))
    depth=0
    for i in range(start,len(source)):
        if source[i]=='{':depth+=1
        elif source[i]=='}':
            depth-=1
            if depth==0:return source[at:i+1]
    raise Stop('Unclosed Bass function')

def validator(core):
    need(sha(core)==BK11_SRC_SHA, 'original authenticated BK11 validator drift')
    old='for(i=6592u;i<BK11B_IMAGE_BYTES;i++)if(image[i]!=255u)return -1;'
    need(core.count(old)==1,'strict FF padding check no longer unique')
    helper=r"""
/* FM812 BBS1 is a versioned trailer INSIDE the existing 8KiB DX7 bank.
 * 4 magic + LE16 version/count/size/flags + LE32 CRC over 1550 voice bytes.
 * Legacy FF trailer is accepted for DX7; Bass remains silent until BBS1.
 * No additional flash sectors, writes, or USB frame opcodes.
 */
static int b123_tail_check(const uint8_t *image)
{
    const uint8_t *p=image+6592u;
    static const uint8_t op_lim[21]={
        99,99,99,99,99,99,99,99,99,99,99,3,3,7,3,7,99,1,31,99,14};
    static const uint8_t gl_lim[19]={
        99,99,99,99,99,99,99,99,31,7,1,99,99,99,99,1,5,7,48};
    unsigned i,v,o,j,allff=1u;
    for(i=6592u;i<BK11B_IMAGE_BYTES;i++)
        if(image[i]!=255u){allff=0u;break;}
    if(allff)return 1;
    if(p[0]!='B'||p[1]!='B'||p[2]!='S'||p[3]!='1'||
       p[4]!=1u||p[5]!=0u || p[6]!=10u||p[7]!=0u||
       p[8]!=155u||p[9]!=0u||p[10]!=0u||p[11]!=0u)
       return 0;
    if(bk11b_le32(p+12u)!=bk11b_crc32_bytes(p+16u,1550u))
        return 0;
    for(i=1566u;i<1600u;i++)if(p[i]!=255u)return 0;
    for(v=0u;v<10u;v++){
        const uint8_t *voice=p+16u+v*155u;
        for(o=0u;o<6u;o++)
            for(j=0u;j<21u;j++)
                if(voice[o*21u+j]>op_lim[j])return 0;
        for(j=0u;j<19u;j++)
            if(voice[126u+j]>gl_lim[j])return 0;
        for(j=145u;j<155u;j++)
            if(voice[j]>=128u)return 0;
    }
    return 1;
}
"""
    core=replace1(core,'int bk11b_bank_validate(',helper+'\nint bk11b_bank_validate(','inject versioned Bass validation')
    core=replace1(core,old,'if(!b123_tail_check(image))return -1;','validate bank trailer')
    return core

BASS_READER=r"""
/* BB123: banks have been validated at boot by BK11B before this path.
 * Voice lookup performs a bounded read from already mapped plain NOR XIP.
 * There is no raw SPI operation or dynamic allocation during note-on. */
static int b123_bass_copy(uint32_t preset,uint8_t out[155])
{
    uint32_t i;const uint8_t *p;
    if(!out || preset>=10u || !bk11h_active() || !bk11h_selected.image)
        return 0;
    p=bk11h_selected.image+6592u;
    if(p[0]!='B'||p[1]!='B'||p[2]!='S'||p[3]!='1')return 0;
    p+=16u+preset*155u;
    for(i=0u;i<155u;i++)out[i]=p[i];
    return 1;
}
"""

def transform(source, core):
    sys.path.insert(0,str(ROOT/'scripts'))
    import beta123_dx7_nor_only as dx7
    need(sha(source)==BASE_SOURCE,'not canonical FM811 source')
    dx7_src,packed=dx7.transform(source)
    need(sha(packed)==DX7_BANK_SHA, 'DX7 ROM not authenticated')
    cv=validator(core)
    dx7_src=replace1(dx7_src,'#include "bk11b_bank.c"',
                     '#include "'+INCLUDE+'"','new validated BK11 module')
    bass_header='static void bb65_patch(uint8_t patch[155])'
    old_fn=function(dx7_src,bass_header)
    need(old_fn.count('switch(bb65_preset)')==1 and
         all(old_fn.count(f'case {i}u:')==1 for i in range(10)) and
         old_fn.count('bb691_apply_bass(patch,(uint32_t)bb65_preset);')==1,
         'original ten Bass generator or operator-edit path changed')
    replacement=(BASS_READER+'\n'+bass_header+'''
{
    uint32_t i;
    if(b123_bass_copy((uint32_t)bb65_preset,patch)){
        /* Keep the established in-RAM per-preset operator editor and
         * project SAVE/LOAD overlays on top of the NOR factory VCED. */
        bb691_apply_bass(patch,(uint32_t)bb65_preset);
        return;
    }
    /* No valid BBS1 bank means no Bass sound; never use stale ROM audio. */
    for(i=0u;i<155u;i++)patch[i]=0u;
    for(i=0u;i<10u;i++)patch[145u+i]=(uint8_t)"NO BASS   "[i];
}''')
    dx7_src=replace1(dx7_src,old_fn,replacement,'Bass generator replaced')
    # Remove the original 155-byte INIT VCED template, now unused.
    pat=(r'static const uint8_t BB65_INIT_VCED\[155\]=\{.*?\};\n'
         r'_Static_assert\(sizeof\(BB65_INIT_VCED\)==155u,'
         r'"Bass INIT VCED must be 155 bytes"\);')
    dx7_src,n=re.subn(pat,'',dx7_src,count=1,flags=re.S)
    need(n==1,'original Bass INIT VCED array not unique')
    namepat=(r'static const char \*const bb65_names\[BB689_PRESET_COUNT\]=\{'
             r'.*?\};')
    found=re.findall(namepat,dx7_src,re.S)
    need(len(found)==1,'original Bass preset name table changed')
    labels=('static char b123_bass_labels[10][11];\n'
            'static const char *const bb65_names[BB689_PRESET_COUNT]={\n'
            +','.join('b123_bass_labels['+str(i)+']' for i in range(10))+'};\n'
            '''static void b123_sync_bass_labels(void)
{
    uint32_t k,i;uint8_t v[155];
    for(k=0u;k<10u;k++){
        if(b123_bass_copy(k,v)){
            for(i=0u;i<10u;i++)
                b123_bass_labels[k][i]=(char)((v[145u+i]>=32u&&v[145u+i]<127u)?v[145u+i]:'?');
        }else {
            for(i=0u;i<10u;i++)
                b123_bass_labels[k][i]="NO BASS   "[i];
        }
        b123_bass_labels[k][10]=0;
    }
}
''')
    # b123_bass_copy is defined alongside bb65_patch, AFTER the Bass
    # name table, so add a forward declaration (and avoid implicit C11 call).
    labels='static int b123_bass_copy(uint32_t preset,uint8_t out[155]);\n'+labels
    dx7_src=replace1(dx7_src,found[0],labels,'dynamic Bass preset names')
    dx7_src=replace1(dx7_src,
                     '    bk11k_boot_mount(); /* D9000: read only, verify entire image before use */',
                     '    bk11k_boot_mount(); /* D9000: read only, verify entire image before use */\n'
                     '    b123_sync_bass_labels(); /* active BBS1 or NO BASS */',
                     'boot-time Bass labels')
    dx7_src=replace1(dx7_src,'#include "beta101_abc_swap_service.c"',
                     'static const char b123_bass_marker[] __attribute__((used))="'+MARK+'";\n'
                     '#include "beta101_abc_swap_service.c"','distinct Bass milestone marker')
    for token in ('BB65_INIT_VCED','switch(bb65_preset)','BB54_PACKED'):
        need(token not in dx7_src,'old DX7/Bass ROM code survived: '+token)
    need(dx7_src.count('b123_bass_copy(')==4,
         'Bass XIP helper call/declaration count changed')
    for anchor in ('bk11k_boot_mount();','bk11j_usb_service()',
                   'bk9_check_slots_before_audio();',
                   'beta101_abc_swap_service.c','b123_sync_bass_labels();'):
        need(dx7_src.count(anchor)==1,'critical feature changed: '+anchor)
    return dx7_src,cv

def build(root=ROOT,*,link=False,package=False):
    root=Path(root).resolve()
    sys.path.insert(0,str(root/'scripts'))
    import beta123_dx7_nor_only as dx7
    src,parent=dx7.verified_parent(root,link=link)
    original=(root/'hardware/ac791n/project/bk11b_bank.c').read_text()
    transformed,validator_src=transform(src,original)
    folder=root/OUT
    need(not folder.is_symlink(),'symlinked output')
    folder.mkdir(parents=True,exist_ok=True)
    file=folder/SRC
    mod=folder/INCLUDE
    need(not file.is_symlink() and not mod.is_symlink(),'symlinked generated source')
    file.write_text(transformed)
    mod.write_text(validator_src)
    report={'stage':'Beta 1.2.3','identity':'FM-1_812',
            'status':'SOURCE ONLY — BBS1 10-VOICE BASS + DX7 NOR',
            'parent_fm811_source_sha256':BASE_SOURCE,
            'parent_fm811_app_sha256':dx7.BASE_APP_SHA,
            'generated_source_sha256':sha(transformed),
            'generated_bk11_validator_sha256':sha(validator_src),
            'bass_vced_total_bytes':1550,'bass_bank_trailer_bytes':1600,
            'new_nor_sectors_allocated':0,'legacy_bk11_dx7_compatible':True,
            'FM811_bbs1_transfer_compatible':False,
            'device_access':False,'flash_approved':False}
    if link:
        import stagebk9_factory_free as bk9
        result={}
        bk9.actual_link(root,folder,file,result)
        need(result.get('result')=='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
             'native JieLi link failed')
        image=(folder/'StageBK9_FM808_APP_LINK_ONLY.bin').read_bytes()
        need(image.count(MARK.encode())==1 and len(image)<dx7.BASE_APP_BYTES,
             'new Bass marker absent or app grew beyond FM811')
        need(result.get('ram_remaining',0)>=3072,'RAM below 3KiB gate')
        report.update(status='REAL JIELI DX7+BASS NOR LINK PASS',
                      linked_app_bytes=len(image),
                      app_bytes_recovered=dx7.BASE_APP_BYTES-len(image),
                      linked_app_sha256=sha(image),
                      ram_remaining=result['ram_remaining'])
    if package:
        import beta110_fm811_candidate as fw
        parent_fw=(root/dx7.PARENT).read_bytes()
        old=fw.NEW
        try:
            fw.NEW='FM-1_812'
            packed=fw.make(root,parent_fw,image)
        finally:
            fw.NEW=old
        output=folder/FIRMWARE
        need(not output.is_symlink(),'symlinked review firmware')
        output.write_bytes(packed)
        need(sha(output.read_bytes())==sha(packed),
             'FM812 review package write altered bytes')
        report.update(status='REAL JIELI DX7+BASS NOR FWSC REVIEW CANDIDATE',
                      fwsc_sha256=sha(packed),filename=str(output))
    (folder/'Beta123_Bass_Review_Report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS:',report['status'])
    if link:
        print('App:',dx7.BASE_APP_BYTES,'→',report['linked_app_bytes'],
              '| saved:',report['app_bytes_recovered'],
              '| RAM:',report['ram_remaining'])
    if package:print('REVIEW ONLY — NOT FLASH APPROVED:',report['filename'])
    print('NO USB, NO M-UPGRADE, NO DEVICE WRITE')
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    modes=ap.add_mutually_exclusive_group()
    modes.add_argument('--source-only',action='store_true')
    modes.add_argument('--link-review',action='store_true')
    modes.add_argument('--package-review-only',action='store_true')
    ap.add_argument('--repo',type=Path,default=ROOT)
    a=ap.parse_args()
    try:
        build(a.repo,link=a.link_review or a.package_review_only,
              package=a.package_review_only)
        return 0
    except (ValueError,OSError,RuntimeError,AssertionError) as exc:
        print('STOP FM812 Bass:',exc,file=sys.stderr)
        return 1

if __name__=='__main__':raise SystemExit(main())
