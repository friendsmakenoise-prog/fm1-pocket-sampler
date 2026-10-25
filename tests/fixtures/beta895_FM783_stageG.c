/* B-Boy Stage G, READ-ONLY physical NOR gap backup. No write, erase or owner grant.
 * Installed FM-1_999 does NOT have this service: future candidate MUST be
 * independently audited for version acceptance, linker, memory and flash.
 *
 * Req (inside SysEx F0/F7): 7D 42 42 01 05 nonceL nonceH pageL pageH chunk.
 * page=0..63, chunk=0..7, 32 raw bytes/chunk, total 512 reads for 16 KiB.
 * Resp: F0 7D 42 42 01 45 nonceL nonceH pageL pageH chunk status flashok
 *       64 7-bit bytes (high & low nibbles per raw byte), checksum7 F7.
 * Physical range exclusively 0x93000 <= off < 0x97000, fixed 32-byte read.
 * The host must confirm exact nonce, page, chunk, checksum and collect every
 * chunk before writing a local backup file. A blank backup grants NO writes.
 */
static const char BB71G_MARKER[] __attribute__((used)) = "BBOY GAP READONLY 71 STAGE G";
#define BB71G_BASE 0x00093000u
#define BB71G_END  0x00097000u
#define BB71G_PAGES 64u
#define BB71G_CHUNKS_PER_PAGE 8u
#define BB71G_READ_BYTES 32u
#define BB71G_REQUEST_LEN 10u
#define BB71G_RESPONSE_LEN 79u
static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void)
{
#if defined(BBOY_PERFORMANCE_GAP_READ_DISABLED) && BBOY_PERFORMANCE_GAP_READ_DISABLED
    /* PERFORMANCE PROFILE: preserve OTA fallback; retired read-only NOR-gap backup. */
    return 0u;
#else
    const uint8_t *p;
    uint32_t n,page,chunk,off,i,sum,irq;
    uint8_t nonceL,nonceH,status=0u;
    uint8_t buf[BB71G_READ_BYTES],wire[BB71G_RESPONSE_LEN];
    if(!ota_frame_get(&p,&n))return 0u;
    if(n!=BB71G_REQUEST_LEN || p[0]!=0x7Du || p[1]!=0x42u ||
       p[2]!=0x42u || p[3]!=0x01u || p[4]!=0x05u ||
       p[5]>=0x80u || p[6]>=0x80u || p[7]>=0x80u ||
       p[8]>=0x80u || p[9]>=BB71G_CHUNKS_PER_PAGE)return 0u;
    page=(uint32_t)p[7] | ((uint32_t)p[8]<<7u);
    if(page>=BB71G_PAGES)return 0u;
    chunk=(uint32_t)p[9]; nonceL=p[5];nonceH=p[6];
    off=BB71G_BASE + page*256u + chunk*BB71G_READ_BYTES;
    if(off<BB71G_BASE || off>BB71G_END-BB71G_READ_BYTES)return 0u;
    ota_frame_done();
    if(!flash_ok)status=1u;
    else if(bb430_seq_running || bb40_preview.active || fm1_in.notes ||
            !bb40_audio_idle())status=2u;
    else {
        irq=irq_save();
        if(ota_fread(off,buf,BB71G_READ_BYTES)!=0)status=3u;
        irq_restore(irq);
    }
    wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;
    wire[4]=0x01u;wire[5]=0x45u;wire[6]=nonceL;wire[7]=nonceH;
    wire[8]=(uint8_t)(page&0x7Fu);
    wire[9]=(uint8_t)((page>>7u)&0x7Fu);
    wire[10]=(uint8_t)chunk; wire[11]=status;
    wire[12]=(uint8_t)(flash_ok!=0u);
    for(i=0u;i<BB71G_READ_BYTES;i++){
        uint8_t x=status==0u?buf[i]:0u;
        wire[13u+i*2u]=(uint8_t)(x>>4u);
        wire[14u+i*2u]=(uint8_t)(x&0x0Fu);
    }
    sum=0u;
    for(i=1u;i<77u;i++)sum+=wire[i];
    wire[77]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);
    wire[78]=0xF7u;
    (void)ota_wire_send(wire,BB71G_RESPONSE_LEN);
    return 1u;
#endif
}
