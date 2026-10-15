/* Executable host-only power-loss and corruption model; NO hardware I/O. */
#include "bb71_project_journal.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint8_t slot0[BB71J_SLOT_SIZE],slot1[BB71J_SLOT_SIZE],scratch[BB71J_SLOT_SIZE];
static uint8_t proj[BB71_MAX_RECORD_BYTES],bank[32],other[32];
static int checks;
#define CHECK(x) do{ checks++; if(!(x)){fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#x);return 1;}}while(0)
static size_t make_proj(uint32_t gen,uint32_t data_size){
    bb71_section sect[2];static uint8_t sequence[7680];size_t n=0;unsigned i;
    for(i=0;i<data_size;i++)sequence[i]=(uint8_t)((i*13u+gen)%251u);
    sect[0]=(bb71_section){BB71_SEC_SEQUENCER,sequence,(uint16_t)data_size};
    sect[1]=(bb71_section){BB71_SEC_GLOBAL,(uint8_t *)"\x78\x00",2u};
    if(bb71_encode(proj,sizeof(proj),bank,gen,sect,2u,&n)!=BB71_OK)return 0u;
    return n;
}
static int model(void){
    bb71_metadata meta;size_t n,j;int chosen;
    for(j=0;j<32;j++)bank[j]=(uint8_t)(j*7u+13u);
    memcpy(other,bank,32);other[0]^=0x7fu;
    n=make_proj(1u,900u);CHECK(n>0);
    CHECK(bb71j_make_fixture(slot0,proj,n,bank)==BB71J_OK);
    memset(slot1,0xff,sizeof(slot1));
    CHECK(bb71j_select(slot0,slot1,bank,&chosen)==BB71J_OK&&chosen==0);
    CHECK(bb71j_select(slot0,slot1,other,&chosen)==BB71J_BANK_MISMATCH);
    n=make_proj(2u,2200u);CHECK(n>0);
    CHECK(bb71j_make_fixture(scratch,proj,n,bank)==BB71J_OK);
    /* Crash at EVERY byte of writing data/footer before commit. */
    for(j=0;j<=BB71J_COMMIT_OFF;j++){
        memset(slot1,0xff,sizeof(slot1));
        memcpy(slot1,scratch,j);
        CHECK(bb71j_select(slot0,slot1,bank,&chosen)==BB71J_OK&&chosen==0);
    }
    /* Commit marker programmed separately after all earlier readback passes. */
    for(j=0;j<BB71J_COMMIT_LENGTH;j++){
        memcpy(slot1,scratch,sizeof(slot1));
        memset(slot1+BB71J_COMMIT_OFF+j,0xff,BB71J_COMMIT_LENGTH-j);
        CHECK(bb71j_select(slot0,slot1,bank,&chosen)==BB71J_OK&&chosen==0);
    }
    memcpy(slot1,scratch,sizeof(slot1));
    CHECK(bb71j_select(slot0,slot1,bank,&chosen)==BB71J_OK&&chosen==1);
    /* Corrupted payload, corrupt footer, torn commit -> old project. */
    slot1[155]^=1u;CHECK(bb71j_select(slot0,slot1,bank,&chosen)==BB71J_OK&&chosen==0);slot1[155]^=1u;
    slot1[BB71J_META_OFF+18u]^=2u;CHECK(bb71j_select(slot0,slot1,bank,&chosen)==BB71J_OK&&chosen==0);slot1[BB71J_META_OFF+18u]^=2u;
    slot1[BB71J_COMMIT_OFF+3u]=0xff;CHECK(bb71j_select(slot0,slot1,bank,&chosen)==BB71J_OK&&chosen==0);slot1[BB71J_COMMIT_OFF+3u]='E';
    /* Interrupted erase/program in INACTIVE slot, old committed survives. */
    for(j=1;j<=BB71J_SLOT_SIZE;j+=19){
        memcpy(slot1,scratch,sizeof(slot1));
        memset(slot1,0xff,j);
        CHECK(bb71j_select(slot0,slot1,bank,&chosen)==BB71J_OK&&chosen==0);
    }
    /* Successful new project and bank fingerprint must be exact. */
    memcpy(slot1,scratch,sizeof(slot1));CHECK(bb71j_validate(slot1,bank,&meta)==BB71J_OK&&meta.generation==2);
    CHECK(bb71j_validate(slot1,other,&meta)==BB71J_BANK_MISMATCH);
    /* Generation counter wraps: 0 is newer than ffffffff. */
    n=make_proj(0xffffffffu,880u);CHECK(bb71j_make_fixture(slot0,proj,n,bank)==BB71J_OK);
    n=make_proj(0u,880u);CHECK(bb71j_make_fixture(slot1,proj,n,bank)==BB71J_OK);
    CHECK(bb71j_select(slot0,slot1,bank,&chosen)==BB71J_OK&&chosen==1);
    /* Record cannot silently truncate above per-slot capacity. */
    {
        static uint8_t large[7800u],add[200u];bb71_section bigger[2];size_t over=0;
        memset(large,0x77,sizeof(large));memset(add,0x5a,sizeof(add));
        bigger[0]=(bb71_section){BB71_SEC_SEQUENCER,large,7800u};
        bigger[1]=(bb71_section){BB71_SEC_GLOBAL,add,200u};
        CHECK(bb71_encode(proj,sizeof(proj),bank,12u,bigger,2u,&over)==BB71_OK);
        CHECK(over>BB71J_MAX_PROJECT);
        CHECK(bb71j_make_fixture(scratch,proj,over,bank)==BB71J_FULL);
        CHECK(bb71j_make_fixture(scratch,proj,over,other)==BB71J_FULL);
    }
    printf("PASS: %d host-only assertions; 8KiB A/B journal, torn writes/erases, CRC, bank, wrap, capacity\n",checks);
    return 0;
}
int main(void){return model();}
