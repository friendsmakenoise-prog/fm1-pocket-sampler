"""B-Boy FM-1_993 / 6.9.8: strictly bounded read-only VM *page* audit.

Runs after fully inherited Beta697 source materialisation; no write/erase
permissions changed. A full 240 KiB scan requires 960 distinct host requests,
each reading at most 256 bytes while the instrument is idle. Every request
returns aggregate 7-bit counters/hash only, never raw flash data.
"""
from __future__ import annotations
BASE='FM-1_992'
PRODUCT='FM-1_993'
FEATURE='BBOY VM PAGE AUDIT READONLY 993'
OTA_ANCHOR='static __attribute__((noinline,used)) void bb_recovery_ota_service(void)'
AUDIO_IDLE_SIGNATURE='static int bb40_audio_idle(void)'
SOURCE_INSERT_ANCHOR='static void show_normal(void)'
DISPATCH_OLD='    if (!bb694_caps_service() && !bb697_probe_service()) bb_recovery_ota_service();'
DISPATCH_NEW='    if (!bb694_caps_service() && !bb697_probe_service() && !bb698_scan_service()) bb_recovery_ota_service();'
SITES=(0xA0000,0xB4000,0xC8000)
PAGE_BYTES=256
PAGES_PER_SLOT=320
CORE=r'''/* Beta698: READ-ONLY NOR page evidence, no sample-storage authorisation.
 * Req (between F0/F7): 7D 42 42 01 03 nonceL nonceH slot pageL pageH.
 * Reply: F0 7D 42 42 01 43 nonceL nonceH slot pageL pageH status
 *        flashok FFcountL FFcountH ZEROcountL ZEROcountH FNV32(5x7-bit)
 *        checksum7 F7.
 * Reads exactly ONE 256-byte page from one of three fixed 80KiB ROM-bounded
 * candidate slots per request, only while the audio engine is quiescent.
 * A completed all-FF scan is NOT permission to write or erase flash.
 */
static const char BB698_MARKER[] __attribute__((used))="BBOY VM PAGE AUDIT READONLY 993";
#define BB698_REQUEST_LEN 10u
#define BB698_RESPONSE_LEN 24u
#define BB698_READ_BYTES 256u
#define BB698_PAGES_PER_SLOT 320u
static __attribute__((noinline,used)) uint32_t bb698_scan_service(void)
{
    const uint8_t *p;
    uint32_t n, page, off, i, sum, irq, fnv=2166136261u;
    uint32_t ff=0u, zeros=0u;
    uint8_t slot,nonceL,nonceH,status=0u;
    uint8_t buf[BB698_READ_BYTES], wire[BB698_RESPONSE_LEN];
    if(!ota_frame_get(&p,&n))return 0u;
    /* Unknown / malformed requests still follow the existing OTA router. */
    if(n!=BB698_REQUEST_LEN || p[0]!=0x7Du || p[1]!=0x42u ||
       p[2]!=0x42u || p[3]!=0x01u || p[4]!=0x03u ||
       p[5]>=0x80u || p[6]>=0x80u || p[7]>=3u ||
       p[8]>=0x80u || p[9]>=0x80u)return 0u;
    page=(uint32_t)p[8] | ((uint32_t)p[9]<<7u);
    if(page>=BB698_PAGES_PER_SLOT)return 0u;
    slot=p[7];nonceL=p[5];nonceH=p[6];
    off=(slot==0u?0x000A0000u:(slot==1u?0x000B4000u:0x000C8000u))
        + page*BB698_READ_BYTES;
    ota_frame_done();
    if(!flash_ok)status=1u;
    else if(bb430_seq_running || bb40_preview.active || fm1_in.notes ||
            !bb40_audio_idle())status=2u;
    else {
        /* Original SLOOP fl_read_ram() requires IRQs disabled during SFC/XIP
         * ownership. Buffer and stack are in RAM; cap to one 256-byte page. */
        irq=irq_save();
        if(ota_fread(off,buf,BB698_READ_BYTES)!=0)status=3u;
        irq_restore(irq);
    }
    if(status==0u){
        for(i=0u;i<BB698_READ_BYTES;i++){
            if(buf[i]==0xFFu)ff++;
            if(buf[i]==0u)zeros++;
            fnv=(fnv^(uint32_t)buf[i])*16777619u;
        }
    }else fnv=0u;
    wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;
    wire[4]=0x01u;wire[5]=0x43u;
    wire[6]=nonceL;wire[7]=nonceH;wire[8]=slot;
    wire[9]=(uint8_t)(page&0x7Fu);wire[10]=(uint8_t)((page>>7u)&0x7Fu);
    wire[11]=status;wire[12]=(uint8_t)(flash_ok!=0u);
    wire[13]=(uint8_t)(ff&0x7Fu);wire[14]=(uint8_t)((ff>>7u)&0x7Fu);
    wire[15]=(uint8_t)(zeros&0x7Fu);wire[16]=(uint8_t)((zeros>>7u)&0x7Fu);
    bb694_put_u32_7(wire+17u,fnv);
    sum=0u;
    for(i=1u;i<22u;i++)sum+=wire[i];
    wire[22]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);
    wire[23]=0xF7u;
    (void)ota_wire_send(wire,BB698_RESPONSE_LEN);
    return 1u;
}
'''

def once(source:str,old:str,new:str,label:str)->str:
    n=source.count(old)
    if n!=1:raise ValueError(f'STOP: {label}: expected unique anchor; found {n}')
    return source.replace(old,new,1)

def patch(source:str)->str:
    if source.count(BASE)!=5 or PRODUCT in source or FEATURE in source:
        raise ValueError('STOP: expected pristine generated Beta697 FM-1_992 source')
    for token in ('static __attribute__((noinline,used)) uint32_t bb697_probe_service(void)',
                  'static __attribute__((noinline,used)) uint32_t bb694_caps_service(void)',
                  'static int ota_fread(', AUDIO_IDLE_SIGNATURE,
                  'static uint8_t flash_ok;', 'bb430_seq_running', 'bb40_preview',
                  'fm1_in.notes', '    ota_frame_done();',
                  '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)'):
        if token not in source:raise ValueError('STOP: inherited read-only/OTA guard missing: '+token)
    if source.count(SOURCE_INSERT_ANCHOR)!=1 or source.count(OTA_ANCHOR)!=1 or source.count(AUDIO_IDLE_SIGNATURE)!=1:
        raise ValueError('STOP: ambiguous B-Boy source anchors')
    if not (source.index(OTA_ANCHOR)<source.index(AUDIO_IDLE_SIGNATURE)<source.index(SOURCE_INSERT_ANCHOR)):
        raise ValueError('STOP: unsafe B-Boy declaration order')
    if source.index('static uint8_t bb430_seq_running;')>source.index(SOURCE_INSERT_ANCHOR):
        raise ValueError('STOP: missing foreground sequencer declaration')
    declaration='static __attribute__((noinline,used)) uint32_t bb698_scan_service(void);'
    source=once(source,OTA_ANCHOR,declaration+'\n'+OTA_ANCHOR,'new forward declaration')
    source=once(source,SOURCE_INSERT_ANCHOR,CORE+'\n'+SOURCE_INSERT_ANCHOR,'bounded probe after audio-idle state')
    source=once(source,DISPATCH_OLD,DISPATCH_NEW,'USB fallback chain')
    source=source.replace(BASE,PRODUCT)
    validate(source)
    return source

def validate(source:str)->None:
    if source.count(PRODUCT)!=5 or BASE in source:raise ValueError('STOP: bad 698 product identity')
    if source.count('"'+FEATURE+'"')!=1:raise ValueError('STOP: missing linked source marker')
    if source.count(DISPATCH_NEW)!=1 or DISPATCH_OLD in source:raise ValueError('STOP: original USB/OTA fallback missing')
    if source.count('#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)')!=1:
        raise ValueError('STOP: original OTA-only write gate modified')
    for token in ('#define BB698_REQUEST_LEN 10u','#define BB698_RESPONSE_LEN 24u',
                  '#define BB698_READ_BYTES 256u','#define BB698_PAGES_PER_SLOT 320u',
                  'page>=BB698_PAGES_PER_SLOT','!bb40_audio_idle()',
                  'ota_fread(off,buf,BB698_READ_BYTES)', 'irq=irq_save();','irq_restore(irq);',
                  'wire[23]=0xF7u;','ota_frame_done();'):
        if token not in CORE:raise ValueError('STOP: scan protocol/read gate missing: '+token)
    for token in ('fl_erase','fl_write','fl_prog','ota_erase(','ota_prog(','ota_commit('):
        if token in CORE:raise ValueError('STOP: write operation referenced by diagnostic')
