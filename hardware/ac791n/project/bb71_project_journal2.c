/* Beta71 Stage I — OFFLINE FORMAT/READER ONLY. NO REAL DEVICE WRITE CODE.
 * The two 256B pages at offsets 0xF00 and 0x1F00 must remain all 0xFF.
 * This avoids the known SLOOP loader's sector-end update-record scan windows.
 * Stock loader ownership/updater retention remain UNPROVEN; never enable writes
 * based on this layout or these tests.
 */
#include "bb71_project_journal2.h"
static const uint8_t jj2_magic[4]={'B','B','J','2'};
static const uint8_t jj2_commit[4]={'D','O','N','E'};
static void jj2_copy(uint8_t *d, const uint8_t *s, size_t n){size_t i;for(i=0;i<n;i++)d[i]=s[i];}
static int jj2_equal(const uint8_t *a, const uint8_t *b, size_t n){uint8_t diff=0;size_t i;for(i=0;i<n;i++)diff|=a[i]^b[i];return diff==0;}
static void jj2_wr32(uint8_t *p,uint32_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);}
static uint32_t jj2_rd32(const uint8_t *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static uint32_t jj2_crc(const uint8_t *p,size_t n){uint32_t c=~0u;size_t i;unsigned j;for(i=0;i<n;i++){c^=p[i];for(j=0;j<8;j++)c=(c>>1)^(0xEDB88320u&(0u-(c&1u)));}return ~c;}
static uint8_t jj2_at(const uint8_t *slot,size_t offset){
    if(offset<BB71J2_FIRST_CAP)return slot[BB71J2_HEADER_SIZE+offset];
    return slot[BB71J2_SECTOR+offset-BB71J2_FIRST_CAP];
}
static void jj2_write(uint8_t *slot,const uint8_t *project,size_t n){
    size_t i;for(i=0;i<n;i++){
        if(i<BB71J2_FIRST_CAP)slot[BB71J2_HEADER_SIZE+i]=project[i];
        else slot[BB71J2_SECTOR+i-BB71J2_FIRST_CAP]=project[i];
    }
}
static int jj2_guards(const uint8_t *slot){size_t i;for(i=0;i<BB71J2_PAGE;i++){
    if(slot[BB71J2_SECTOR-BB71J2_PAGE+i]!=0xFFu || slot[2u*BB71J2_SECTOR-BB71J2_PAGE+i]!=0xFFu)return 0;
}return 1;}
int bb71j2_prepare(uint8_t *slot,const uint8_t *project,size_t n,const uint8_t *bank){
    bb71_section sec[BB71_MAX_SECTIONS];bb71_metadata m;size_t i;int rc;
    if(!slot||!project||!bank)return BB71J2_INVALID;
    if(n>BB71J2_MAX_PROJECT)return BB71J2_FULL;
    rc=bb71_decode(project,n,bank,sec,BB71_MAX_SECTIONS,&m);
    if(rc!=BB71_OK)return rc==BB71_BANK_MISMATCH?BB71J2_BANK_MISMATCH:BB71J2_INVALID;
    for(i=0;i<BB71J2_SLOT_SIZE;i++)slot[i]=0xFFu;
    jj2_write(slot,project,n);
    jj2_copy(slot,jj2_magic,4u);
    jj2_wr32(slot+4u,(uint32_t)n);
    jj2_wr32(slot+8u,m.generation);
    jj2_wr32(slot+12u,jj2_crc(project,n));
    jj2_wr32(slot+16u,jj2_crc(slot,16u));
    /* Commit marker remains erased until all data + metadata is verified. */
    return BB71J2_OK;
}
int bb71j2_fixture_commit(uint8_t *slot){
    if(!slot||!jj2_equal(slot,jj2_magic,4)||!jj2_guards(slot)||
       !jj2_equal(slot+BB71J2_COMMIT_OFFSET,(const uint8_t[]){0xFFu,0xFFu,0xFFu,0xFFu},4u))return BB71J2_INVALID;
    jj2_copy(slot+BB71J2_COMMIT_OFFSET,jj2_commit,4);return BB71J2_OK;
}
int bb71j2_validate(const uint8_t *slot,const uint8_t *bank,
                   uint8_t *scratch,size_t cap,bb71_metadata *out){
    bb71_section sec[BB71_MAX_SECTIONS];bb71_metadata m;uint32_t n;size_t i;int rc;
    if(!slot||!bank||!scratch||!out||cap<BB71J2_MAX_PROJECT)return BB71J2_INVALID;
    if(!jj2_equal(slot,jj2_magic,4)||!jj2_equal(slot+BB71J2_COMMIT_OFFSET,jj2_commit,4)||
       !jj2_guards(slot)|| jj2_rd32(slot+16u)!=jj2_crc(slot,16u))return BB71J2_INVALID;
    n=jj2_rd32(slot+4u);
    if(n<BB71_HEADER_BYTES||n>BB71J2_MAX_PROJECT)return BB71J2_INVALID;
    for(i=20u;i<BB71J2_COMMIT_OFFSET;i++)if(slot[i]!=0xFFu)return BB71J2_INVALID;
    for(i=0;i<n;i++)scratch[i]=jj2_at(slot,i);
    for(i=n;i<BB71J2_MAX_PROJECT;i++)if(jj2_at(slot,i)!=0xFFu)return BB71J2_INVALID;
    if(jj2_rd32(slot+12u)!=jj2_crc(scratch,n))return BB71J2_INVALID;
    rc=bb71_decode(scratch,n,bank,sec,BB71_MAX_SECTIONS,&m);
    if(rc==BB71_BANK_MISMATCH)return BB71J2_BANK_MISMATCH;
    if(rc!=BB71_OK || m.generation!=jj2_rd32(slot+8u))return BB71J2_INVALID;
    *out=m;return BB71J2_OK;
}
int bb71j2_select(const uint8_t *a,const uint8_t *b,const uint8_t *bank,
                 uint8_t *scratch,size_t cap,int *winner){
    bb71_metadata ma,mb;int ra,rb;
    if(!a||!b||!bank||!scratch||!winner)return BB71J2_INVALID;
    ra=bb71j2_validate(a,bank,scratch,cap,&ma);rb=bb71j2_validate(b,bank,scratch,cap,&mb);
    if(ra==BB71J2_OK&&rb==BB71J2_OK){uint32_t delta=mb.generation-ma.generation;
        *winner=(delta!=0u&&delta<0x80000000u)?1:0;return BB71J2_OK;}
    if(ra==BB71J2_OK){*winner=0;return BB71J2_OK;}
    if(rb==BB71J2_OK){*winner=1;return BB71J2_OK;}
    return (ra==BB71J2_BANK_MISMATCH||rb==BB71J2_BANK_MISMATCH)?BB71J2_BANK_MISMATCH:BB71J2_INVALID;
}
