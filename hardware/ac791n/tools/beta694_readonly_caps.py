"""FM-1 B-Boy Beta 6.9.4: *read-only* USB capability report overlay.

Adds only a bounded, opt-in non-commercial SysEx command to the existing
foreground USB service. The original OTA/identity service processes every
other frame exactly as before. No physical-flash data reads and no flash
writes, storage permission changes, stream handlers, or voice-path edits.
"""
from __future__ import annotations

BASE='FM-1_990'
PRODUCT='FM-1_991'
FEATURE='BBOY USB READONLY CAPS 991'
SERVICE='static void service_update(void)'
OTA_ANCHOR='static __attribute__((noinline,used)) void bb_recovery_ota_service(void)'

# SysEx (excluding F0/F7): [7D, 42, 42, 01, 01, nonce_low, nonce_high]
# Reply: [7D, 42, 42, 01, 41, nonce_low,nonce_high,flash_ok,codec,slots,
#         writes_enabled, 5*uint32_as_base128littleendian,check7]
# 5 uint32 values: declared flash bytes, ROM sample bytes, protected VM start,
# protected VM end, verified writable bytes (ZERO, pending hardware validation).
# Unique *non-commercial* 0x7D tag, separate from the 00 59 OTA namespace.

CORE=r'''/* B-Boy 6.9.4: read-only, non-commercial SysEx capability report.
 * This does not read/erase/program flash. The stock V15 geometry is a pinned
 * *reservation*, never a claim about available space. Boot-time flash_ok
 * was set by the existing read-only JEDEC check before USB was started.
 */
static const char BB694_CAPS_MARKER[] __attribute__((used))="BBOY USB READONLY CAPS 991";
#define BB694_REQ_LEN 7u
#define BB694_WIRE_LEN 39u
static void bb694_put_u32_7(uint8_t *p,uint32_t n)
{
    uint32_t i;
    for(i=0u;i<5u;i++){p[i]=(uint8_t)(n&0x7Fu);n>>=7u;}
}
static __attribute__((noinline,used)) uint32_t bb694_caps_service(void)
{
    const uint8_t *p;
    uint32_t n,i,sum;
    uint8_t wire[BB694_WIRE_LEN];
    if(!ota_frame_get(&p,&n))return 0u;
    /* Do not consume identity, firmware update, or unrelated SysEx frames. */
    if(n!=BB694_REQ_LEN || p[0]!=0x7Du || p[1]!=0x42u ||
       p[2]!=0x42u || p[3]!=0x01u || p[4]!=0x01u ||
       p[5]>=0x80u || p[6]>=0x80u)return 0u;
    wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;
    wire[4]=0x01u;wire[5]=0x41u;
    wire[6]=p[5];wire[7]=p[6];
    /* Release the receiver before sending: USB TX can briefly poll USB. */
    ota_frame_done();
    wire[8]=(uint8_t)(flash_ok!=0u); /* verified JEDEC ID at existing boot */
    wire[9]=1u;       /* codec: G.711 u-law mono */
    wire[10]=3u;      /* three current fixed ROM banks A/B/C */
    wire[11]=0u;      /* absolutely no writable sample storage enabled */
    bb694_put_u32_7(wire+12u,0x00100000u); /* stock declared flash size */
    bb694_put_u32_7(wire+17u,230400u);    /* 3 x 76800 encoded ROM samples */
    bb694_put_u32_7(wire+22u,0x00097000u); /* stock V15 VM reservation start */
    bb694_put_u32_7(wire+27u,0x000ED000u); /* stock V15 VM reservation end */
    bb694_put_u32_7(wire+32u,0u); /* VERIFIED writable sample bytes: NONE */
    sum=0u;
    for(i=1u;i<37u;i++)sum+=wire[i];
    wire[37]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);
    wire[38]=0xF7u;
    (void)ota_wire_send(wire,BB694_WIRE_LEN);
    return 1u;
}
'''


def once(src:str,old:str,new:str,reason:str)->str:
    found=src.count(old)
    if found!=1:raise ValueError(f'STOP: {reason} anchor count {found}, expected one')
    return src.replace(old,new,1)


def patch(source:str,feature_labels:tuple[str,...])->str:
    if source.count(BASE)!=5 or PRODUCT in source or FEATURE in source:
        raise ValueError('STOP: Beta694 requires pristine generated Beta693 FM-1_990 source')
    # Check exactly one signed recovery anchor and a single service update call.
    if source.count(OTA_ANCHOR)!=1 or source.count(SERVICE)!=1:
        raise ValueError('STOP: OTA anchor or foreground service changed')
    original='    bb_recovery_ota_service();'
    if source.count(original)!=1:
        raise ValueError('STOP: firmware update service entry missing/ambiguous')
    if '    bb_recovery_usb_poll();' not in source or '#include "ota.c"' not in source:
        raise ValueError('STOP: existing USB/OTA integration missing')
    if '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)' not in source:
        raise ValueError('STOP: OTA-only flash-write gate changed')
    # New handler defined after ota.c, before the live, noinline OTA/recovery
    # anchors. All legacy OTA source, its function calls and its ISR remain.
    source=once(source,OTA_ANCHOR,CORE+'\n'+OTA_ANCHOR,'caps hook before original OTA anchor')
    source=once(source,original,
            '    if (!bb694_caps_service()) bb_recovery_ota_service();',
            'foreground dispatch (all other traffic forwarded unchanged)')
    # Source product labels must match identity used by FWSC and compiled app.
    for label in feature_labels:
        source=once(source,'"'+label+' 990"','"'+label+' 991"',
                    'existing feature marker '+label)
    source=source.replace(BASE,PRODUCT)
    validate(source,feature_labels)
    return source


def validate(source:str,feature_labels:tuple[str,...])->None:
    if source.count(PRODUCT)!=5 or BASE in source:
        raise ValueError('STOP: firmware product identity not uniquely promoted')
    if source.count('"'+FEATURE+'"')!=1:
        raise ValueError('STOP: new USB capability anchor missing')
    for label in feature_labels:
        if source.count('"'+label+' 991"')!=1:
            raise ValueError('STOP: failed prior feature marker promotion '+label)
    if source.count('    if (!bb694_caps_service()) bb_recovery_ota_service();')!=1:
        raise ValueError('STOP: normal OTA dispatch missing')
    if '    ota_service();' not in source or source.count(OTA_ANCHOR)!=1:
        raise ValueError('STOP: stock-compatible OTA service not retained')
    if '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)' not in source:
        raise ValueError('STOP: OTA-only write range changed')
    if any(x in CORE for x in ('fl_erase', 'fl_prog', 'ota_prog(', 'ota_commit(', 'ota_erase(', 'ota_fread(', 'fl_read_ram(')):
        raise ValueError('STOP: new caps code unexpectedly touches storage')
