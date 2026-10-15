/* Native C test: compile ACTUAL BBP1 codec + ACTUAL device SysEx handler. */
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "bb71_project_format.c"
#define BB71_RAM_CAP 8192u
#define BB71D_SEQ_LEN 100u
#define BB71D_BASS_LEN 100u
#define BB71D_SAMPLE_LEN 100u
#define BB71D_SYNTH_LEN 100u
#define BB71D_MIX_LEN 100u
#define BB71D_DRUM_LEN 2132u
static uint8_t bb71_record[BB71_RAM_CAP];
static uint8_t bb71_bank[32];
static size_t bb71_record_size;
static uint8_t bb71_record_valid,bb71_status;
static uint32_t bb71_generation;
static struct {uint32_t notes;} fm1_in;
static uint8_t busy,req[128],rep[256];
static uint32_t reqn,repn,reply_count,restored;
static int bb71_snapshot_allowed(uint32_t notes){return !notes && !busy;}
static void bb71_restore_snapshot(uint32_t notes){
    bb71_section sec[7];bb71_metadata m;
    if(!bb71_snapshot_allowed(notes))return;
    if(bb71_decode(bb71_record,bb71_record_size,bb71_bank,sec,7u,&m)!=BB71_OK)return;
    if(m.section_count==7u && sec[0].tag==1u && sec[6].tag==7u){restored++;bb71_status=2u;}
}
static int ota_frame_get(const uint8_t **ptr,uint32_t *n){
    if(!reqn)return 0;
    *ptr=req;*n=reqn;return 1;
}
static void ota_frame_done(void){reqn=0;}
static int ota_wire_send(const uint8_t *data,uint32_t n){
    assert(n<=sizeof(rep));memcpy(rep,data,n);repn=n;reply_count++;return 0;
}
#include "bb72_project_sync.c"
static void post(uint8_t op,uint16_t nonce,uint16_t index,const uint8_t *payload,int corrupt){
    uint32_t n=0u,sum=0u,i;
    req[n++]=0x7D;req[n++]=0x42;req[n++]=0x42;req[n++]=0x01;
    req[n++]=op;req[n++]=nonce&127;req[n++]=nonce>>7;
    if(op==0x11u || op==0x12u || op==0x13u){req[n++]=index&127;req[n++]=index>>7;}
    if(op==0x13u)for(i=0u;i<32u;i++){
       uint8_t v=payload?payload[i]:0;req[n++]=v>>4;req[n++]=v&15;
    }
    for(i=0u;i<n;i++)sum+=req[i];
    req[n++]=(127-(sum&127))&127;if(corrupt)req[n-1]^=1;
    reqn=n;repn=0;
    assert(bb72_sync_service()==1);assert(reqn==0);assert(repn==77);
    assert(rep[0]==0xF0 && rep[1]==0x7D && rep[5]==op+0x40 && rep[76]==0xF7);
    sum=0;for(i=1u;i<=75u;i++)sum+=rep[i];assert((sum&127)==127);
}
static unsigned status(void){return rep[8];}
static unsigned sync_reply_index(void){return rep[9]|(rep[10]<<7);}
int main(void){
    uint8_t encoded[8192],secdata[7][14],tmp[32];size_t n=0u,i;
    bb71_section sections[7];
    for(i=0;i<32;i++)bb71_bank[i]=(uint8_t)(i*7);
    for(i=0;i<7;i++){
        memset(secdata[i],(int)(i+1),sizeof(secdata[i]));
        sections[i]=(bb71_section){(uint16_t)(i+1),secdata[i],sizeof(secdata[i])};
    }
    assert(bb71_encode(encoded,sizeof(encoded),bb71_bank,48u,sections,7u,&n)==BB71_OK);
    assert(n==56+7*4+7*14);
    post(0x10,333,0,NULL,0);assert(status()==1);
    busy=1;post(0x12,333,(uint16_t)n,NULL,0);assert(status()==2);busy=0;
    post(0x12,333,(uint16_t)n,NULL,0);assert(status()==0 && bb71_record_valid==0);
    post(0x13,333,1,encoded+32,0);assert(status()==5); /* out of order */
    for(i=0;i<(n+31)/32;i++){
        memset(tmp,0,sizeof(tmp));
        size_t available=n-i*32>32?32:n-i*32;
        memcpy(tmp,encoded+i*32,available);
        post(0x13,333,(uint16_t)i,tmp,0);assert(status()==0 && sync_reply_index()==i+1);
        if(i==0){post(0x13,333,0,tmp,0);assert(status()==0 && sync_reply_index()==1);}
    }
    post(0x14,333,0,NULL,0);
    assert(status()==0 && bb71_record_valid && restored==1);
    post(0x14,333,0,NULL,0);assert(status()==0 && restored==1); /* lost ACK retry */
    assert(bb71_record_size==n && bb71_generation==48);
    post(0x10,333,0,NULL,0);assert(status()==0 && sync_reply_index()==n);
    for(i=0;i<(n+31)/32;i++){
        post(0x11,333,(uint16_t)i,NULL,0);assert(status()==0);
        size_t k,available=n-i*32>32?32:n-i*32;
        for(k=0;k<available;k++)assert(((rep[11+k*2]<<4)|rep[12+k*2])==encoded[i*32+k]);
    }
    post(0x12,999,(uint16_t)n,NULL,0);assert(status()==0);
    post(0x13,999,0,encoded,1);assert(status()==3 && bb72_next_chunk==0);
    post(0x15,999,0,NULL,0);assert(status()==0 && !bb71_record_valid);
    puts("PASS: actual BBP1 codec and USB service, STOP, BEGIN, ordered writes, ACK retries, commit, read, abort, checksum");
    return 0;
}
