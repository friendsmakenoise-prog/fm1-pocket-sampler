/* Beta 1.2.4 pure C parser: layout parity with bboy_beta124_drum_bank.py.
 * SOURCE / HOST TESTS ONLY. Deliberately contains no XIP address,
 * flash operation, USB frame service, interrupt hook or app linker glue.
 * Future firmware adaptation requires independently approved storage.
 */
#include "beta124_drum_image.h"
#ifndef B124_DRUM_FEED_WDT
#define B124_DRUM_FEED_WDT() ((void)0)
#endif

static const uint32_t b124_cap[B124_PADS]={
    8192u,12288u,8192u,16384u,4096u,12288u,8192u,8192u,
    20480u,8192u,8192u,12288u,53248u,24576u,8192u,8192u};
static const uint32_t b124_rate[B124_PADS]={
    24000u,24000u,16000u,24000u,24000u,16000u,16000u,16000u,
    16000u,16000u,24000u,16000u,12000u,24000u,24000u,16000u};
static const uint8_t b124_keys[B124_PADS]={
    7u,6u,4u,3u,2u,5u,1u,0u,8u,9u,10u,11u,12u,13u,14u,15u};

static uint32_t b124_u32(const uint8_t *p){
    return (uint32_t)p[0]|((uint32_t)p[1]<<8u)|
           ((uint32_t)p[2]<<16u)|((uint32_t)p[3]<<24u);
}
static uint32_t b124_crc(const uint8_t *p,size_t n){
    uint32_t crc=0xffffffffu;size_t i;unsigned bit;
    for(i=0u;i<n;i++){
        crc^=p[i];
        for(bit=0u;bit<8u;bit++)
            crc=(crc>>1u)^(0xedb88320u&(0u-(crc&1u)));
    }
    return ~crc;
}
/* BN25 is an OFFLINE-PROVEN future extension. Its two metadata sectors
 * describe the same 16 pads but the SECOND header has a reserved 4-byte
 * CRC16 compensating nonce at bytes 32..35 and its own CRC32 at 28..31.
 * No physical NOR writer, runtime permission or USB command is added.
 * Old BBD1 dual-identical metadata is still accepted unchanged. */
static uint32_t b124_meta_crc(const uint8_t *m){
    uint32_t c=0xffffffffu;size_t off;unsigned bit;
    for(off=0u;off<B124_SECTOR;off++){
        if(off>=28u&&off<32u)continue;
        c^=m[off];
        for(bit=0u;bit<8u;bit++)
            c=(c>>1u)^(0xedb88320u&(0u-(c&1u)));
    }
    return ~c;
}
unsigned b124_physical_key_to_voice(unsigned key){
    return key>=1u&&key<=B124_PADS?b124_keys[key-1u]:0xffffffffu;
}
int b124_drum_validate(const uint8_t *src,size_t count,b124_drum_image *out){
    uint32_t pos=B124_META_SECTORS*B124_SECTOR;
    uint32_t i,j,calc;
    const uint8_t *m=src;
    uint8_t ext;
    if(out){out->valid=0u;for(i=0u;i<B124_PADS;i++){
        out->slot[i].data=0;out->slot[i].length=0u;
        out->slot[i].capacity=0u;out->slot[i].rate_hz=0u;}}
    if(!src||!out||count!=B124_BYTES)return -1;
    ext=(uint8_t)(src[36u]=='B'&&src[37u]=='N'&&
                  src[38u]=='2'&&src[39u]=='5'&&
                  src[B124_SECTOR+36u]=='B'&&
                  src[B124_SECTOR+37u]=='N'&&
                  src[B124_SECTOR+38u]=='2'&&
                  src[B124_SECTOR+39u]=='5');
    for(i=0u;i<B124_SECTOR;i++){
        if(src[i]!=src[i+B124_SECTOR] &&
           !(ext && i>=28u && i<36u))return -2;
    }
    if(m[0]!='B'||m[1]!='B'||m[2]!='D'||m[3]!='1'||
       b124_u32(m+4u)!=1u||b124_u32(m+8u)!=B124_PADS||
       b124_u32(m+12u)!=B124_META_SECTORS||
       b124_u32(m+16u)!=54u||b124_u32(m+20u)!=B124_BYTES)
       return -3;
    /* Each BN25 metadata copy has independently validated CRC32.
     * Extension never relaxes per-pad rate, length, CRC32 or FF padding. */
    calc=b124_meta_crc(m);
    if(calc!=b124_u32(m+28u))return -4;
    if(ext&&b124_meta_crc(src+B124_SECTOR)!=
            b124_u32(src+B124_SECTOR+28u))return -9;
    for(i=0u;i<B124_PADS;i++){
        const uint8_t *row=m+64u+40u*i;
        uint32_t id=b124_u32(row);
        uint32_t off=b124_u32(row+4u);
        uint32_t capacity=b124_u32(row+8u);
        uint32_t length=b124_u32(row+12u);
        uint32_t rate=b124_u32(row+16u);
        uint32_t crc=b124_u32(row+20u);
        if(id!=i||off!=pos||capacity!=b124_cap[i]||
           !length||length>capacity||rate!=b124_rate[i]||
           capacity>B124_BYTES-pos)return -5;
        if(b124_crc(src+pos,length)!=crc)return -6;
        for(j=length;j<capacity;j++)
            if(src[pos+j]!=255u)return -7;
        out->slot[i].data=src+pos;
        out->slot[i].rate_hz=rate;
        out->slot[i].length=length;
        out->slot[i].capacity=capacity;
        pos+=capacity;
        B124_DRUM_FEED_WDT(); /* Optional boot-time hardware watchdog */
    }
    if(pos!=B124_BYTES)return -8;
    out->valid=1u;
    return 0;
}
