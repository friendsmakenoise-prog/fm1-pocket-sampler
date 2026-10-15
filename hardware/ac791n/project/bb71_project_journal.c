/* Pure format functions. No flash drivers, no assignment of physical addresses.
 * Slot layout: [project <=7936B] [256B metadata page, last 4B commit].
 * Requirements on any FUTURE transport: two independently erasable 8KiB
 * slots; inactive erase only; data readback; metadata readback; last-byte
 * commit marker written as FINAL operation; never erase sole good record.
 */
#include "bb71_project_journal.h"
static void jcopy(uint8_t *out,const uint8_t *in,size_t n){
    volatile uint8_t *dst=out;
    size_t i;for(i=0u;i<n;i++)dst[i]=in[i];
}
static void ju32(uint8_t *p,uint32_t v){
    p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);
}
static uint32_t jr32(const uint8_t *p){
    return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
}
static uint32_t jcrc(const uint8_t *p,size_t n){
    uint32_t c=0xFFFFFFFFu;size_t i;unsigned bit;
    for(i=0u;i<n;i++){
        c^=(uint32_t)p[i];
        for(bit=0;bit<8u;bit++)c=(c>>1)^(0xEDB88320u&(0u-(c&1u)));
    }
    return c^0xFFFFFFFFu;
}
static int jeq(const uint8_t *a,const uint8_t *b,size_t n){
    size_t i;uint8_t delta=0;
    for(i=0;i<n;i++)delta|=(uint8_t)(a[i]^b[i]);
    return delta==0u;
}
static const uint8_t magic[4]={'B','B','J','1'};
static const uint8_t commit[4]={'D','O','N','E'};
int bb71j_make_fixture(uint8_t *output,const uint8_t *project,size_t n,
                       const uint8_t *bank){
    bb71_metadata m;bb71_section s[BB71_MAX_SECTIONS];size_t i;
    if(!output||!project||!bank)return BB71J_INVALID;
    if(n>BB71J_MAX_PROJECT)return BB71J_FULL;
    if(bb71_decode(project,n,bank,s,BB71_MAX_SECTIONS,&m)!=BB71_OK)return BB71J_INVALID;
    /* In-memory fixture for tests ONLY. No storage is erased/programmed here. */
    for(i=0;i<BB71J_SLOT_SIZE;i++)output[i]=0xFFu;
    jcopy(output,project,n);
    jcopy(output+BB71J_META_OFF,magic,4u);
    ju32(output+BB71J_META_OFF+4u,(uint32_t)n);
    ju32(output+BB71J_META_OFF+8u,m.generation);
    ju32(output+BB71J_META_OFF+12u,jcrc(project,n));
    ju32(output+BB71J_META_OFF+16u,jcrc(output+BB71J_META_OFF,16u));
    jcopy(output+BB71J_COMMIT_OFF,commit,4u);
    return BB71J_OK;
}
int bb71j_validate(const uint8_t *slot,const uint8_t *bank,bb71_metadata *m){
    uint32_t n,gen;size_t i;bb71_section s[BB71_MAX_SECTIONS];bb71_metadata tmp;
    int rc;
    if(!slot||!bank||!m)return BB71J_INVALID;
    if(!jeq(slot+BB71J_COMMIT_OFF,commit,4u) ||
       !jeq(slot+BB71J_META_OFF,magic,4u))return BB71J_INVALID;
    n=jr32(slot+BB71J_META_OFF+4u);gen=jr32(slot+BB71J_META_OFF+8u);
    if(n<BB71_HEADER_BYTES||n>BB71J_MAX_PROJECT ||
       jr32(slot+BB71J_META_OFF+12u)!=jcrc(slot,n) ||
       jr32(slot+BB71J_META_OFF+16u)!=jcrc(slot+BB71J_META_OFF,16u))return BB71J_INVALID;
    for(i=n;i<BB71J_META_OFF;i++)if(slot[i]!=0xFFu)return BB71J_INVALID;
    for(i=BB71J_META_OFF+20u;i<BB71J_COMMIT_OFF;i++)if(slot[i]!=0xFFu)return BB71J_INVALID;
    rc=bb71_decode(slot,n,bank,s,BB71_MAX_SECTIONS,&tmp);
    if(rc==BB71_BANK_MISMATCH)return BB71J_BANK_MISMATCH;
    if(rc!=BB71_OK||tmp.generation!=gen)return BB71J_INVALID;
    *m=tmp;return BB71J_OK;
}
int bb71j_select(const uint8_t *a,const uint8_t *b,const uint8_t *bank,int *winner){
    bb71_metadata ma,mb;int ra,rb;
    if(!a||!b||!bank||!winner)return BB71J_INVALID;
    ra=bb71j_validate(a,bank,&ma);rb=bb71j_validate(b,bank,&mb);
    if(ra==BB71J_OK && rb==BB71J_OK){
        uint32_t delta=mb.generation-ma.generation;
        *winner=(delta!=0u&&delta<0x80000000u)?1:0;return BB71J_OK;
    }
    if(ra==BB71J_OK){*winner=0;return BB71J_OK;}
    if(rb==BB71J_OK){*winner=1;return BB71J_OK;}
    return (ra==BB71J_BANK_MISMATCH||rb==BB71J_BANK_MISMATCH)?BB71J_BANK_MISMATCH:BB71J_INVALID;
}
