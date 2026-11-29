/* Host-only B195 wire and state regression; no flash HAL. */
#include <assert.h>
#include <string.h>
#include "beta195_packed_restore_core.h"
static unsigned starts,chunks,finishes,aborts;
static int region=1;static uint32_t oldcrc=0x12345678u;
static int classify(void*c,uint8_t b,uint32_t*out){(void)c;(void)b;*out=oldcrc;return region;}
static int begin(void*c,uint8_t b,uint16_t n,uint32_t crc,int backed){(void)c;(void)b;(void)n;assert(crc==0x87654321u);assert(backed==(region==1));starts++;return 0;}
static int chunk(void*c,uint8_t b,uint16_t n,uint16_t i,const uint8_t*p){(void)c;(void)b;(void)n;(void)i;assert(p[0]==0xa5u&&p[127]==0xa5u);chunks++;return 0;}
static int finish(void*c,uint8_t b,uint16_t n,uint32_t crc){(void)c;(void)b;(void)n;assert(crc==0x87654321u);finishes++;return 0;}
static void aborter(void*c,uint8_t b){(void)c;(void)b;aborts++;}
static b195_backend f={classify,begin,chunk,finish,aborter,0};
static b195_session s;static b183_answer a;
static uint8_t run(uint8_t op,uint8_t bank,uint16_t idx,uint8_t count,uint32_t now,int idle,int physical,int corrupt){
    uint8_t p[159]={0x7d,0x42,0x42,7,op,11,0,bank,(uint8_t)(idx&127u),(uint8_t)(idx>>7u),count};
    uint8_t raw[128];unsigned i,len,sum=0u;
    if(op==B195_DATA){memset(raw,0xa5,sizeof raw);assert(b183_pack128(raw,128,p+11,147)==147);len=159;}
    else{
        uint8_t d[10]={0x21,0x43,0x65,0x87,0x78,0x56,0x34,0x12,9,0};
        for(i=0;i<count;i++){p[11+2*i]=d[i]>>4;p[12+2*i]=d[i]&15;}
        len=12+2*count;
    }
    for(i=0;i<len-1;i++)sum+=p[i];p[len-1]=(uint8_t)((127-(sum&127))&127);
    if(corrupt)p[len-1]^=1;
    assert(b195_receive(&s,&f,idle,physical,now,p,len,&a)==1);
    return a.status;
}
int main(void){
    unsigned i;
    assert(run(B195_BEGIN,0,0,10,0,1,1,0)==B183_LOCKED&&starts==0);
    b195_note_backup(&s,0,9,oldcrc,1);
    assert(run(B195_BEGIN,0,0,10,2,1,0,0)==B183_LOCKED&&starts==0);
    b195_note_backup(&s,0,9,oldcrc,3);
    assert(run(B195_BEGIN,1,0,10,4,1,1,0)==B183_LOCKED&&starts==0);
    b195_note_backup(&s,0,9,oldcrc,5);oldcrc^=1;
    assert(run(B195_BEGIN,0,0,10,6,1,1,0)==B183_LOCKED&&starts==0);oldcrc^=1;
    b195_note_backup(&s,0,9,oldcrc,7);
    assert(run(B195_BEGIN,0,0,10,180007,1,1,0)==B183_LOCKED&&starts==0);
    b195_note_backup(&s,0,9,oldcrc,9);
    assert(run(B195_BEGIN,0,0,10,10,1,1,0)==B183_ACCEPT&&starts==1&&!s.proof.valid);
    assert(run(B195_DATA,0,1,0,11,1,0,0)==B186_SESSION&&aborts==1&&chunks==0);
    b195_note_backup(&s,3,9,oldcrc,12);
    assert(run(B195_BEGIN,3,0,10,13,1,1,0)==B183_ACCEPT);
    for(i=0;i<64;i++)assert(run(B195_DATA,3,(uint16_t)i,0,14+i,1,0,0)==B183_ACCEPT);
    assert(run(B195_FINISH,3,0,0,80,1,0,0)==B186_VERIFIED&&finishes==1&&chunks==64&&!s.active);
    assert(run(B195_BEGIN,3,0,10,81,1,1,0)==B183_LOCKED);
    region=2;assert(run(B195_BEGIN,0,0,4,82,1,1,0)==B183_LOCKED);
    region=0;assert(run(B195_BEGIN,0,0,4,83,1,1,0)==B183_ACCEPT);
    assert(run(B195_DATA,0,0,0,84,1,0,1)==B183_INVALID&&!s.active&&aborts==2);
    assert(run(B195_BEGIN,0,0,4,85,1,1,0)==B183_ACCEPT);
    b195_tick(&s,&f,1,10085);assert(!s.active&&aborts==3);
    assert(run(B195_BEGIN,0,0,4,10086,1,1,0)==B183_ACCEPT);
    for(i=0;i<600;i++)assert(run(B195_DATA,0,(uint16_t)i,0,10087+i,1,0,0)==B183_ACCEPT);
    assert(run(B195_FINISH,0,0,0,10688,1,0,0)==B186_VERIFIED&&finishes==2&&chunks==664);
    return 0;
}
