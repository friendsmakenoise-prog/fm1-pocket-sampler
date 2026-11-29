/* Host NOR mock: exactly one pad, audio first, two metadata sectors last. */
#include <assert.h>
#include <string.h>
#include "beta197_packed_drum_core.h"
#include "beta183_packed128_codec.h"
static uint8_t flash[B126_END-B126_BASE],payload[128];
static unsigned erased,programmed,unmounted,finals,checks;
static int rd(void*c,uint32_t a,uint8_t*p,uint32_t n){(void)c;assert(a>=B126_BASE&&a+n<=B126_END);memcpy(p,flash+a-B126_BASE,n);return 0;}
static int er(void*c,uint32_t a){(void)c;assert(a>=B126_BASE&&a+4096<=B126_END&&!(a&4095));memset(flash+a-B126_BASE,255,4096);erased++;return 0;}
static int wr(void*c,uint32_t a,const uint8_t*p,uint32_t n){(void)c;assert(n==32&&a>=B126_BASE&&a+n<=B126_END);memcpy(flash+a-B126_BASE,p,n);programmed++;return 0;}
static int current(void*c,uint32_t crc){(void)c;return crc==1?0:-1;}
static int target(void*c,uint32_t crc){(void)c;checks++;return crc==2?0:-1;}
static int final(void*c){(void)c;finals++;return 0;}
static void unmount(void*c){(void)c;unmounted++;}
static b126_backend f={rd,er,wr,current,final,unmount,0,1};
static b197_session s;static b126_receiver r;static b183_answer a;
static uint8_t run(uint8_t op,uint8_t sector,uint16_t index,uint32_t x,uint32_t y,uint8_t physical,uint32_t now){
    uint8_t p[159]={0x7d,0x42,0x42,7,op,11,0,sector,(uint8_t)(index&127),(uint8_t)(index>>7),0};
    unsigned i,sum=0,n=12;
    if(op==B197_DATA){assert(b183_pack128(payload,128,p+11,147)==147);n=159;}
    if(op==B197_BEGIN||op==B197_SELECT){
        p[10]=8;n=28;
        for(i=0;i<8;i++){uint8_t v=(uint8_t)((i<4?x:y)>>((i%4)*8));p[11+i*2]=v>>4;p[12+i*2]=v&15;}
    }
    for(i=0;i<n-1;i++)sum+=p[i];
    p[n-1]=(uint8_t)(127-(sum&127));
    assert(b197_receive(&s,&r,&f,target,1,physical,now,p,n,&a)==1);
    return a.status;
}
static void sector(uint8_t n,uint32_t now){
    uint8_t full[4096];uint32_t oldcrc,newcrc;unsigned i;
    memset(full,42,sizeof full);memset(payload,42,sizeof payload);
    oldcrc=b126_crc32(0,flash+n*4096,4096);newcrc=b126_crc32(0,full,4096);
    assert(run(B197_SELECT,n,0,oldcrc,newcrc,0,now)==B126_ACCEPT);
    for(i=0;i<32;i++)assert(run(B197_DATA,n,i,0,0,0,now+1+i)==B126_ACCEPT);
    assert(run(B197_SEAL,n,0,0,0,0,now+34)==B126_VERIFIED);
}
int main(void){
    memset(flash,255,sizeof flash);
    assert(run(B197_BEGIN,8,0,1,2,0,1)==B126_LOCKED&&unmounted==0);
    assert(run(B197_BEGIN,8,0,1,2,1,2)==B126_ACCEPT);
    assert(run(B197_SELECT,4,0,0,1,0,3)==B126_LOCKED&&erased==0&&!s.active);
    assert(run(B197_BEGIN,8,0,1,2,1,4)==B126_ACCEPT);
    assert(run(B197_SELECT,0,0,0,1,0,5)==B126_LOCKED&&erased==0);
    assert(run(B197_BEGIN,8,0,1,2,1,6)==B126_ACCEPT);
    sector(2,10);sector(0,50);sector(1,90);
    assert(run(B197_VERIFY,0,0,0,0,0,125)==B126_VERIFIED);
    assert(erased==3&&programmed==384&&checks==1&&finals==1&&!s.active&&!r.mode);
    assert(run(B197_BEGIN,8,0,1,2,1,130)==B126_ACCEPT);
    b197_tick(&s,&r,1,10130);assert(!s.active&&!r.mode);
    assert(run(B197_BEGIN,8,0,1,2,1,10131)==B126_ACCEPT);
    assert(run(B197_VERIFY,0,0,0,0,0,10132)==B126_ORDER&&finals==1);
    return 0;
}
