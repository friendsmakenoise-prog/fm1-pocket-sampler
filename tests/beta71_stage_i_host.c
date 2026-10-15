/* Host-only Stage I journal tests, no hardware drivers. */
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include "bb71_project_format.h"
#include "bb71_project_journal2.h"
#define REQUIRE(x) do { if(!(x)){fprintf(stderr,"FAIL %d: %s\n",__LINE__,#x);return 1;} }while(0)
static uint8_t slot_a[BB71J2_SLOT_SIZE],slot_b[BB71J2_SLOT_SIZE],work[BB71J2_SLOT_SIZE];
static uint8_t rec[BB71_MAX_RECORD_BYTES],data[8000],scratch[BB71J2_MAX_PROJECT];
static uint8_t bank[32],other[32];
static size_t build(size_t want,uint32_t gen){
    bb71_section s;size_t n=0,i;
    for(i=0;i<sizeof data;i++)data[i]=(uint8_t)(i*31u+7u);
    s.tag=BB71_SEC_SEQUENCER;s.bytes=data;s.length=(uint16_t)(want-BB71_HEADER_BYTES-4u);
    if(bb71_encode(rec,sizeof rec,bank,gen,&s,1,&n)!=BB71_OK)return 0;
    return n;
}
/* Simulated NOR: all operations 1->0 only; never run on physical hardware. */
static void erase(uint8_t *s){size_t i;for(i=0;i<BB71J2_SLOT_SIZE;i++)s[i]=255u;}
static int prog(uint8_t *s,const uint8_t *data,size_t off,size_t len){size_t i;
    if((off&255u)+len>256u||len>256u)return 0;
    for(i=0;i<len;i++)if((s[off+i]&data[i])!=data[i])return 0;
    for(i=0;i<len;i++)s[off+i]&=data[i];
    return 1;
}
int main(void){bb71_metadata m;size_t n,i,j;int winner,rc;
    for(i=0;i<32;i++){bank[i]=(uint8_t)i;other[i]=(uint8_t)(i+1u);}
    /* Independent maximum from host-verified Stage D: exactly 7473 bytes. */
    n=build(7473u,11u);REQUIRE(n==7473u);
    REQUIRE(BB71J2_MAX_PROJECT==7616u);
    REQUIRE(bb71j2_prepare(slot_a,rec,n,bank)==BB71J2_OK);
    REQUIRE(bb71j2_validate(slot_a,bank,scratch,sizeof scratch,&m)==BB71J2_INVALID);
    REQUIRE(bb71j2_fixture_commit(slot_a)==BB71J2_OK);
    REQUIRE(bb71j2_validate(slot_a,bank,scratch,sizeof scratch,&m)==BB71J2_OK);
    REQUIRE(m.generation==11u&&m.record_bytes==n);
    REQUIRE(bb71j2_validate(slot_a,other,scratch,sizeof scratch,&m)==BB71J2_BANK_MISMATCH);
    REQUIRE(bb71j2_select(slot_a,slot_a,bank,scratch,sizeof scratch,&winner)==BB71J2_OK);
    REQUIRE(winner==0);
    /* Every SLOOP-record scan page must be entirely erased in BOTH copies. */
    for(i=0;i<2;i++)for(j=0;j<256;j++)
        REQUIRE(slot_a[i*4096u+3840u+j]==0xFFu);
    REQUIRE(BB71J2_MAX_PROJECT-7473u==143u);
    /* Full capacity and one byte over maximum. */
    n=build(7616u,12u);REQUIRE(n==7616u);
    REQUIRE(bb71j2_prepare(work,rec,n,bank)==BB71J2_OK);
    n=build(7617u,12u);REQUIRE(n==7617u);
    REQUIRE(bb71j2_prepare(work,rec,n,bank)==BB71J2_FULL);
    /* Generation 12 candidate in slot B; interrupt at any 256B page. */
    n=build(7473u,12u);REQUIRE(n==7473u);
    REQUIRE(bb71j2_prepare(work,rec,n,bank)==BB71J2_OK);
    for(i=0;i<BB71J2_SLOT_SIZE/256u;i++){
        erase(slot_b);
        for(j=0;j<i;j++)REQUIRE(prog(slot_b,work+j*256u,j*256u,256u));
        rc=bb71j2_select(slot_a,slot_b,bank,scratch,sizeof scratch,&winner);
        REQUIRE(rc==BB71J2_OK && winner==0);
    }
    erase(slot_b);
    for(j=0;j<BB71J2_SLOT_SIZE/256u;j++)REQUIRE(prog(slot_b,work+j*256u,j*256u,256u));
    REQUIRE(bb71j2_select(slot_a,slot_b,bank,scratch,sizeof scratch,&winner)==BB71J2_OK && winner==0);
    /* A torn commit must not beat the intact previous project. */
    for(i=0;i<4;i++){
        uint8_t committed[4]={'D','O','N','E'};
        erase(slot_b);
        for(j=0;j<BB71J2_SLOT_SIZE/256u;j++)REQUIRE(prog(slot_b,work+j*256u,j*256u,256u));
        REQUIRE(prog(slot_b,committed,60u,i));
        REQUIRE(bb71j2_select(slot_a,slot_b,bank,scratch,sizeof scratch,&winner)==BB71J2_OK && winner==0);
    }
    erase(slot_b);
    for(j=0;j<BB71J2_SLOT_SIZE/256u;j++)REQUIRE(prog(slot_b,work+j*256u,j*256u,256u));
    {uint8_t marker[4]={'D','O','N','E'};REQUIRE(prog(slot_b,marker,60u,4u));}
    REQUIRE(bb71j2_select(slot_a,slot_b,bank,scratch,sizeof scratch,&winner)==BB71J2_OK && winner==1);
    /* Damage the newer copy's payload and ensure older wins. */
    slot_b[100u]^=0x01u;
    REQUIRE(bb71j2_select(slot_a,slot_b,bank,scratch,sizeof scratch,&winner)==BB71J2_OK && winner==0);
    /* Bad guard page is always rejected, even with otherwise valid checksum. */
    slot_a[4096u-256u]=0u;
    REQUIRE(bb71j2_validate(slot_a,bank,scratch,sizeof scratch,&m)==BB71J2_INVALID);
    printf("STAGE I HOST TESTS PASS: record worst=%u; guarded capacity=%u; recovery and corruption tests passed\n",7473u,(unsigned)BB71J2_MAX_PROJECT);
    return 0;
}
