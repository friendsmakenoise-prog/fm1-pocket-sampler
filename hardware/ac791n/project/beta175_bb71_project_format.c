#include "bb71_project_format.h"
/* JieLi's freestanding firmware toolchain has no <string.h> header.
 * Keep copies/comparisons self-contained and avoid libc/builtin dependencies.
 * Volatile destination stores prevent optimising the loop to an external memcpy.
 */
static void bb71_copy_bytes(uint8_t *dst, const uint8_t *src, size_t length)
{
    volatile uint8_t *p=dst;
    size_t i;
    for(i=0u;i<length;i++) p[i]=src[i];
}
static int bb71_equal_bytes(const uint8_t *a, const uint8_t *b, size_t length)
{
    size_t i;
    uint8_t diff=0u;
    for(i=0u;i<length;i++) diff|=(uint8_t)(a[i]^b[i]);
    return diff==0u;
}

#define BB71_MAGIC0 'B'
#define BB71_MAGIC1 'B'
#define BB71_MAGIC2 'P'
#define BB71_MAGIC3 '1'

static void bb71_u16(uint8_t *p, uint16_t x)
{
    p[0]=(uint8_t)x; p[1]=(uint8_t)(x>>8);
}
static void bb71_u32(uint8_t *p, uint32_t x)
{
    p[0]=(uint8_t)x; p[1]=(uint8_t)(x>>8);
    p[2]=(uint8_t)(x>>16); p[3]=(uint8_t)(x>>24);
}
static uint16_t bb71_get16(const uint8_t *p)
{
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1]<<8));
}
static uint32_t bb71_get32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1]<<8) |
           ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}
/* Standard CRC32 (reflected IEEE), including zeroed CRC field bytes. */
static __attribute__((minsize)) uint32_t bb71_crc(const uint8_t *p, size_t n)
{
    uint32_t crc=0xFFFFFFFFu;
    size_t i; unsigned b;
    for(i=0;i<n;i++) {
        uint8_t x=(i>=16u && i<20u)?0u:p[i];
        crc^=(uint32_t)x;
        for(b=0;b<8u;b++) crc=(crc>>1)^(0xEDB88320u & (0u-(crc&1u)));
    }
    return crc^0xFFFFFFFFu;
}

__attribute__((minsize)) int bb71_encode(uint8_t *out, size_t capacity, const uint8_t bank_sha256[32],
                uint32_t generation, const bb71_section *sections,
                size_t count, size_t *written)
{
    size_t i,j,pos=BB71_HEADER_BYTES;
    if(!out || !bank_sha256 || !sections || !written || !count ||
       count>BB71_MAX_SECTIONS || capacity<BB71_HEADER_BYTES)
        return BB71_BAD_ARGUMENT;
    if(capacity>BB71_MAX_RECORD_BYTES) capacity=BB71_MAX_RECORD_BYTES;
    /* Full validation BEFORE writing output: no half-formed record. */
    for(i=0;i<count;i++) {
        if(!sections[i].tag || !sections[i].length || !sections[i].bytes)
            return BB71_BAD_ARGUMENT;
        for(j=0;j<i;j++) if(sections[j].tag==sections[i].tag)
            return BB71_BAD_ARGUMENT;
        if(pos+4u>capacity || (size_t)sections[i].length>capacity-pos-4u)
            return BB71_TOO_LARGE;
        pos+=4u+sections[i].length;
    }
    out[0]=BB71_MAGIC0;out[1]=BB71_MAGIC1;
    out[2]=BB71_MAGIC2;out[3]=BB71_MAGIC3;
    bb71_u16(out+4u,BB71_FORMAT_VERSION);
    bb71_u16(out+6u,BB71_HEADER_BYTES);
    bb71_u32(out+8u,(uint32_t)pos);
    bb71_u32(out+12u,generation);
    bb71_u32(out+16u,0u);
    bb71_copy_bytes(out+20u,bank_sha256,32u);
    bb71_u16(out+52u,(uint16_t)count);
    bb71_u16(out+54u,0u); /* reserved flags */
    pos=BB71_HEADER_BYTES;
    for(i=0;i<count;i++) {
        bb71_u16(out+pos,sections[i].tag);
        bb71_u16(out+pos+2u,sections[i].length);
        pos+=4u;
        bb71_copy_bytes(out+pos,sections[i].bytes,sections[i].length);
        pos+=sections[i].length;
    }
    bb71_u32(out+16u,bb71_crc(out,pos));
    *written=pos;
    return BB71_OK;
}

__attribute__((minsize)) int bb71_decode(const uint8_t *p, size_t n, const uint8_t *expected_bank,
                bb71_section *views, size_t view_capacity, bb71_metadata *meta)
{
    size_t pos,j,k; uint16_t count,tag,len,prior[BB71_MAX_SECTIONS];
    if(!p || !meta || (views==NULL && view_capacity!=0u))
        return BB71_BAD_ARGUMENT;
    if(n<BB71_HEADER_BYTES || n>BB71_MAX_RECORD_BYTES ||
       p[0]!=BB71_MAGIC0 || p[1]!=BB71_MAGIC1 ||
       p[2]!=BB71_MAGIC2 || p[3]!=BB71_MAGIC3 ||
       bb71_get16(p+4u)!=BB71_FORMAT_VERSION ||
       bb71_get16(p+6u)!=BB71_HEADER_BYTES ||
       bb71_get32(p+8u)!=n || bb71_get16(p+54u)!=0u)
        return BB71_BAD_RECORD;
    count=bb71_get16(p+52u);
    if(!count || count>BB71_MAX_SECTIONS || count>view_capacity ||
       bb71_get32(p+16u)!=bb71_crc(p,n))
        return BB71_BAD_RECORD;
    /* Fully inspect structure, section count and unique nonzero tags first. */
    pos=BB71_HEADER_BYTES;
    for(j=0;j<count;j++) {
        if(pos>n || n-pos<4u) return BB71_BAD_RECORD;
        tag=bb71_get16(p+pos);len=bb71_get16(p+pos+2u);pos+=4u;
        if(!tag || !len || (size_t)len>n-pos) return BB71_BAD_RECORD;
        for(k=0;k<j;k++) if(prior[k]==tag) return BB71_BAD_RECORD;
        prior[j]=tag;
        pos+=len;
    }
    if(pos!=n)return BB71_BAD_RECORD;
    if(expected_bank && !bb71_equal_bytes(p+20u,expected_bank,32u))
        return BB71_BANK_MISMATCH;
    pos=BB71_HEADER_BYTES;
    for(j=0;j<count;j++) {
        tag=bb71_get16(p+pos);len=bb71_get16(p+pos+2u);pos+=4u;
        if(views) {views[j].tag=tag;views[j].length=len;views[j].bytes=p+pos;}
        pos+=len;
    }
    meta->generation=bb71_get32(p+12u);
    meta->record_bytes=(uint32_t)n;
    meta->section_count=count;
    bb71_copy_bytes(meta->bank_sha256,p+20u,32u);
    return BB71_OK;
}

__attribute__((minsize)) int bb71_choose_latest(const uint8_t *record0, size_t size0,
                       const uint8_t *record1, size_t size1,
                       const uint8_t expected_bank[32], int *index)
{
    bb71_section scratch[BB71_MAX_SECTIONS];
    bb71_metadata a,b;
    int ra,rb;
    if(!expected_bank || !index)return BB71_BAD_ARGUMENT;
    ra=bb71_decode(record0,size0,expected_bank,scratch,BB71_MAX_SECTIONS,&a);
    rb=bb71_decode(record1,size1,expected_bank,scratch,BB71_MAX_SECTIONS,&b);
    if(ra==BB71_OK && rb==BB71_OK) {
        /* Signed subtraction supports monotonic counter wrap; half-range
           ambiguous is handled deterministically by retaining record 0. */
        uint32_t d=b.generation-a.generation;
        *index=(d!=0u && d<0x80000000u)?1:0;
        return BB71_OK;
    }
    if(ra==BB71_OK) {*index=0;return BB71_OK;}
    if(rb==BB71_OK) {*index=1;return BB71_OK;}
    return (ra==BB71_BANK_MISMATCH || rb==BB71_BANK_MISMATCH)?
        BB71_BANK_MISMATCH:BB71_BAD_RECORD;
}
