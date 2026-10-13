"""Beta 6.9.9: two fixed 256-byte positive-control reads from known programmed app flash.

This verifies that the physical NOR read path is not simply returning 0xFF everywhere.
No new write/erase/storage permissions. The host compares the fingerprints with
physical flash.bin bytes from the exact beta699 firmware package.
"""
BASE='FM-1_993'
PRODUCT='FM-1_994'
FEATURE='BBOY PHYSICAL READ CONTROL 994'
DISPATCH_OLD='    if (!bb694_caps_service() && !bb697_probe_service() && !bb698_scan_service()) bb_recovery_ota_service();'
DISPATCH_NEW='    if (!bb694_caps_service() && !bb697_probe_service() && !bb698_scan_service() && !bb699_control_service()) bb_recovery_ota_service();'
OTA_ANCHOR='static __attribute__((noinline,used)) void bb_recovery_ota_service(void)'
AUDIO_IDLE_SIGNATURE='static int bb40_audio_idle(void)'
SOURCE_INSERT_ANCHOR='static void show_normal(void)'
CONTROLS=(0x4000,0x5000)
SIZE=256
CORE=r'''/* Beta699 physical flash read path positive control; no raw flash bytes returned.
 * Request: 7D 42 42 01 04 nonceL nonceH site (site=0 app header, 1 app data).
 * Response F0 7D 42 42 01 44 nonceL nonceH site status flashok
 *          ffL ffH zeroL zeroH fnv[5] chk7 F7.
 * This cannot authorise persistent sample writes or prove storage ownership.
 */
static const char BB699_MARKER[] __attribute__((used))="BBOY PHYSICAL READ CONTROL 994";
#define BB699_REQUEST_LEN 8u
#define BB699_RESPONSE_LEN 22u
#define BB699_READ_BYTES 256u
static __attribute__((noinline,used)) uint32_t bb699_control_service(void)
{
    const uint8_t *p;
    uint32_t n,off,i,irq,fnv=2166136261u,sum,ff=0u,zero=0u;
    uint8_t site,nonceL,nonceH,status=0u;
    uint8_t buf[BB699_READ_BYTES],wire[BB699_RESPONSE_LEN];
    if(!ota_frame_get(&p,&n))return 0u;
    if(n!=BB699_REQUEST_LEN || p[0]!=0x7Du || p[1]!=0x42u ||
       p[2]!=0x42u || p[3]!=0x01u || p[4]!=0x04u ||
       p[5]>=0x80u || p[6]>=0x80u || p[7]>=2u)return 0u;
    site=p[7];nonceL=p[5];nonceH=p[6];
    off=(site==0u?0x00004000u:0x00005000u);
    ota_frame_done();
    if(!flash_ok)status=1u;
    else if(bb430_seq_running || bb40_preview.active || fm1_in.notes ||
            !bb40_audio_idle())status=2u;
    else {
        irq=irq_save();
        if(ota_fread(off,buf,BB699_READ_BYTES)!=0)status=3u;
        irq_restore(irq);
    }
    if(status==0u){
        for(i=0u;i<BB699_READ_BYTES;i++){
            if(buf[i]==0xFFu)ff++;
            if(buf[i]==0u)zero++;
            fnv=(fnv^(uint32_t)buf[i])*16777619u;
        }
    }else fnv=0u;
    wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;
    wire[4]=0x01u;wire[5]=0x44u;
    wire[6]=nonceL;wire[7]=nonceH;wire[8]=site;
    wire[9]=status;wire[10]=(uint8_t)(flash_ok!=0u);
    wire[11]=(uint8_t)(ff&0x7Fu);wire[12]=(uint8_t)((ff>>7u)&0x7Fu);
    wire[13]=(uint8_t)(zero&0x7Fu);wire[14]=(uint8_t)((zero>>7u)&0x7Fu);
    bb694_put_u32_7(wire+15u,fnv);
    sum=0u;
    for(i=1u;i<20u;i++)sum+=wire[i];
    wire[20]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);
    wire[21]=0xF7u;
    (void)ota_wire_send(wire,BB699_RESPONSE_LEN);
    return 1u;
}
'''

def once(src,old,new,label):
    n=src.count(old)
    if n!=1:raise ValueError(f'STOP: {label}: expected 1 insertion point, saw {n}')
    return src.replace(old,new,1)

def patch(src):
    if src.count(BASE)!=5 or PRODUCT in src or FEATURE in src:
        raise ValueError('STOP: expected pristine linked Beta698 source identity')
    for need in (
        '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)',
        'static uint8_t flash_ok;', 'static int ota_fread(',
        'static __attribute__((noinline,used)) uint32_t bb694_caps_service(void)',
        'static __attribute__((noinline,used)) uint32_t bb697_probe_service(void)',
        'static __attribute__((noinline,used)) uint32_t bb698_scan_service(void)',
        AUDIO_IDLE_SIGNATURE,OTA_ANCHOR,SOURCE_INSERT_ANCHOR,
        'bb430_seq_running','bb40_preview','fm1_in.notes','    ota_frame_done();',DISPATCH_OLD):
        if need not in src:raise ValueError('STOP: inherited hardware anchor absent: '+need)
    if not (src.index(OTA_ANCHOR)<src.index(AUDIO_IDLE_SIGNATURE)<src.index(SOURCE_INSERT_ANCHOR)):
        raise ValueError('STOP: unsafe forward declaration / core placement')
    src=once(src,OTA_ANCHOR,'static __attribute__((noinline,used)) uint32_t bb699_control_service(void);\n'+OTA_ANCHOR,'forward declaration')
    src=once(src,SOURCE_INSERT_ANCHOR,CORE+'\n'+SOURCE_INSERT_ANCHOR,'positive-control service after audio idle')
    src=once(src,DISPATCH_OLD,DISPATCH_NEW,'inherited USB recovery fallback')
    src=src.replace(BASE,PRODUCT)
    validate(src)
    return src

def validate(src):
    if src.count(PRODUCT)!=5 or BASE in src or src.count('"'+FEATURE+'"')!=1:
        raise ValueError('STOP: identity/marker integration failed')
    if src.count(DISPATCH_NEW)!=1 or DISPATCH_OLD in src:
        raise ValueError('STOP: original capability/probe/scan/OTA chain broken')
    if src.count('#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)')!=1:
        raise ValueError('STOP: OTA-only flash write guard was changed')
    for x in ('#define BB699_REQUEST_LEN 8u','#define BB699_RESPONSE_LEN 22u',
              '#define BB699_READ_BYTES 256u','p[7]>=2u',
              '0x00004000u','0x00005000u','!bb40_audio_idle()',
              'bb430_seq_running','bb40_preview.active','fm1_in.notes',
              'ota_fread(off,buf,BB699_READ_BYTES)', 'irq=irq_save();','irq_restore(irq);',
              'ota_frame_done();','wire[21]=0xF7u;'):
        if x not in CORE:raise ValueError('STOP: flash read control guard missing: '+x)
    for banned in ('fl_erase(', 'fl_write(', 'fl_prog(', 'ota_erase(', 'ota_prog(', 'ota_commit('):
        if banned in CORE:raise ValueError('STOP: write/erase operation in positive-control handler')
