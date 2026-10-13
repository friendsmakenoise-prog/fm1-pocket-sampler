"""FM-1 B-Boy Beta 6.9.7: bounded READ-ONLY sample-region fingerprints.

This is a firmware candidate source patch, NOT flash authorisation. Uses the
existing SLOOP OTA flash-read helper; absolutely no store/write/erase changes.
Fixed sites only; 32 bytes per request, no address in the USB request.
"""
from __future__ import annotations
BASE='FM-1_991'
PRODUCT='FM-1_992'
FEATURE='BBOY VM FINGERPRINT READONLY 992'
OTA_ANCHOR='static __attribute__((noinline,used)) void bb_recovery_ota_service(void)'
SOURCE_INSERT_ANCHOR='static void show_normal(void)'
AUDIO_IDLE_SIGNATURE='static int bb40_audio_idle(void)'
DISPATCH_OLD='    if (!bb694_caps_service()) bb_recovery_ota_service();'
DISPATCH_NEW='    if (!bb694_caps_service() && !bb697_probe_service()) bb_recovery_ota_service();'
# Source-level diagnostic sampling sites *inside stock VM*, away from OTA stage.
# These addresses are design candidates, not established free/writable sectors.
SITES=(0xA0000,0xB4000,0xC8000)
CORE=r'''/* Beta 6.9.7: read-only, BOUNDED 32-byte NOR diagnostic. NO new writes.
 * Probe request: F0 7D 42 42 01 02 nonceL nonceH site(0..2) F7.
 * Reply: F0 7D 42 42 01 42 nonceL nonceH site status flashok ffcount
 *        zerocount FNV32_as_five_7bit checksum7 F7.
 * Sites are fixed; no host-selected address, no private/OTA/USR sector reads.
 * A small sample CANNOT establish that any sector is vacant/writable.
 */
static const char BB697_MARKER[] __attribute__((used))="BBOY VM FINGERPRINT READONLY 992";
#define BB697_REQUEST_LEN 8u
#define BB697_RESPONSE_LEN 20u
#define BB697_READ_LEN 32u
static __attribute__((noinline,used)) uint32_t bb697_probe_service(void)
{
    const uint8_t *p;
    uint32_t n,i,off,sum,irq,fnv=2166136261u;
    uint8_t buf[BB697_READ_LEN],wire[BB697_RESPONSE_LEN];
    uint8_t site,nonceL,nonceH,status=0u,ff=0u,zeros=0u;
    if(!ota_frame_get(&p,&n))return 0u;
    /* All nonmatching packets still reach original OTA/identity service. */
    if(n!=BB697_REQUEST_LEN || p[0]!=0x7Du || p[1]!=0x42u ||
       p[2]!=0x42u || p[3]!=0x01u || p[4]!=0x02u ||
       p[5]>=0x80u || p[6]>=0x80u || p[7]>=3u)return 0u;
    site=p[7];nonceL=p[5];nonceH=p[6];
    /* Source-level fixed addresses, all within declared VM, outside OTA. */
    off=site==0u?0x000A0000u:(site==1u?0x000B4000u:0x000C8000u);
    ota_frame_done();
    /* Refuse to touch physical flash if identity unknown or performance active. */
    if(!flash_ok)status=1u;
    else if(bb430_seq_running || bb40_preview.active || fm1_in.notes ||
            !bb40_audio_idle())status=2u;
    else {
        /* fl_read_ram requires IRQs disabled whenever the SFC/XIP is offline.
         * The 32-byte buffer is on the stack (RAM) and IRQs are restored
         * only AFTER the SFC hardware has returned to its previous mode. */
        irq=irq_save();
        if(ota_fread(off,buf,BB697_READ_LEN)!=0)status=3u;
        irq_restore(irq);
    }
    if(status==0u){
        for(i=0u;i<BB697_READ_LEN;i++){
            if(buf[i]==0xFFu)ff++;
            if(buf[i]==0u)zeros++;
            fnv=(fnv^(uint32_t)buf[i])*16777619u;
        }
    }else fnv=0u;
    wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;
    wire[4]=0x01u;wire[5]=0x42u;
    /* Response contains only 7-bit MIDI data bytes, no sampled raw flash. */
    wire[6]=nonceL;wire[7]=nonceH;wire[8]=site;
    wire[9]=status;wire[10]=(uint8_t)(flash_ok!=0u);
    wire[11]=ff;wire[12]=zeros;
    bb694_put_u32_7(wire+13u,fnv);
    sum=0u;
    for(i=1u;i<18u;i++)sum+=wire[i];
    wire[18]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);
    wire[19]=0xF7u;
    (void)ota_wire_send(wire,BB697_RESPONSE_LEN);
    return 1u;
}
'''

def once(s:str,a:str,b:str,label:str)->str:
    n=s.count(a)
    if n!=1: raise ValueError(f'STOP: {label}: expected one anchor, found {n}')
    return s.replace(a,b,1)

def patch(s:str)->str:
    if s.count(BASE)!=5 or PRODUCT in s or FEATURE in s:
        raise ValueError('STOP: pristine generated Beta694 FM-1_991 source required')
    for token in ('static __attribute__((noinline,used)) uint32_t bb694_caps_service(void)',
                  'static int ota_fread(', AUDIO_IDLE_SIGNATURE,
                  'static uint8_t flash_ok;', 'bb430_seq_running', 'bb40_preview',
                  'fm1_in.notes', '    ota_frame_done();',
                  '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)'):
        if token not in s: raise ValueError('STOP: inherited source/flash guard missing: '+token)
    # The B-Boy sampler and sequencer declarations arrive after the OTA hook.
    # Place the implementation after their definitions, just before the
    # pre-existing display entry point. A function placed at OTA_ANCHOR would
    # reference undeclared B-Boy symbols and would NOT compile.
    if s.count(SOURCE_INSERT_ANCHOR)!=1 or s.count(AUDIO_IDLE_SIGNATURE)!=1:
        raise ValueError('STOP: B-Boy source insertion/audio-idle anchor ambiguous')
    if not (s.index(OTA_ANCHOR) < s.index(AUDIO_IDLE_SIGNATURE) < s.index(SOURCE_INSERT_ANCHOR)):
        raise ValueError('STOP: unexpected OTA/audio-idle/display declaration order')
    if s.index('static uint8_t bb430_seq_running;')>s.index(SOURCE_INSERT_ANCHOR):
        raise ValueError('STOP: sequencer state appears after probe insertion')
    # service_update() is earlier in the translation unit. Add a matching
    # prototype before the inherited OTA anchor and retain the definition
    # only after B-Boy's quiescence helpers and sequencer state.
    declaration='static __attribute__((noinline,used)) uint32_t bb697_probe_service(void);'
    if declaration in s:
        raise ValueError('STOP: unexpected existing Beta697 prototype')
    s=once(s,OTA_ANCHOR,declaration+'\n'+OTA_ANCHOR,
           'probe forward declaration before original OTA')
    s=once(s,SOURCE_INSERT_ANCHOR,CORE+'\n'+SOURCE_INSERT_ANCHOR,
           'new probe after B-Boy audio/sequence state declarations')
    s=once(s,DISPATCH_OLD,DISPATCH_NEW,'original OTA fallback')
    s=s.replace(BASE,PRODUCT)
    validate(s)
    return s

def validate(s:str)->None:
    if s.count(PRODUCT)!=5 or BASE in s:raise ValueError('STOP: Beta697 identity not unique')
    if s.count('"'+FEATURE+'"')!=1:raise ValueError('STOP: probe marker missing')
    if s.count(DISPATCH_NEW)!=1 or DISPATCH_OLD in s:raise ValueError('STOP: OTA dispatcher invalid')
    if s.count('#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)')!=1:
        raise ValueError('STOP: inherited write range modified')
    if not all(x in s for x in ('#define BB697_RESPONSE_LEN 20u','wire[19]=0xF7u;',
                                'if(n!=BB697_REQUEST_LEN','ota_fread(off,buf,BB697_READ_LEN)',
                                'irq=irq_save();','irq_restore(irq);','!bb40_audio_idle()')):
        raise ValueError('STOP: new probe contract violated')
    for forbidden in ('fl_erase','fl_write','fl_prog','ota_erase(','ota_prog('):
        if forbidden in CORE:raise ValueError('STOP: diagnostic introduces flash write function')
