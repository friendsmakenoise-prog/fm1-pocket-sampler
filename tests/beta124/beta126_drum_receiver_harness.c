/* B-BOY Beta126: physical-address and USB transaction harness.
 * Fake NOR lives entirely in host RAM. NO firmware/HAL device writes. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "beta126_drum_wire_core.h"

static uint8_t nor[B126_COUNT*B126_SECTOR];
static unsigned erases,programs,unmounted,final_called;
static int rd(void*ctx,uint32_t a,uint8_t*p,uint32_t n){
    (void)ctx;
    if(a<B126_BASE||n>32u||a-B126_BASE+n>sizeof(nor))return -1;
    memcpy(p,nor+a-B126_BASE,n);return 0;
}
static int er(void*ctx,uint32_t a){
    (void)ctx;
    if(a<B126_BASE||a>=B126_END||(a&4095u))return -1;
    memset(nor+a-B126_BASE,0xff,4096u);erases++;return 0;
}
static int prog(void*ctx,uint32_t a,const uint8_t*p,uint32_t n){
    unsigned i;(void)ctx;
    if(a<B126_BASE||a+n>B126_END||n!=32u||(a&31u))return -1;
    for(i=0;i<n;i++)nor[a-B126_BASE+i]&=p[i];
    programs++;return 0;
}
static int current(void*ctx,uint32_t sum){
    (void)ctx;
    return b126_crc32(0,nor,sizeof(nor))==sum?0:-1;
}
static int finish(void*ctx){(void)ctx;final_called++;return 0;}
static void unmount(void*ctx){(void)ctx;unmounted++;}
static b126_backend backend={
    rd,er,prog,current,finish,unmount,0,1
};
static b126_receiver recv;
static b126_answer ans;

static int step(uint8_t op,unsigned nonce,uint8_t slot,uint16_t idx,
                const uint8_t*data,unsigned n,uint8_t idle,uint8_t chord){
    uint8_t frame[B126_FRAME_MAX],response[B126_REPLY_MAX];
    unsigned i,sum=0u;size_t len;
    if(n>32u)return -1;
    frame[0]=0x7d;frame[1]=0x42;frame[2]=0x42;frame[3]=0x05;
    frame[4]=op;frame[5]=nonce&127;frame[6]=(nonce>>7)&127;
    frame[7]=slot;frame[8]=idx&127;frame[9]=(idx>>7)&127;
    frame[10]=n;
    for(i=0;i<n;i++){
        frame[11+2*i]=data[i]>>4;
        frame[12+2*i]=data[i]&15;
    }
    for(i=0;i<11+2*n;i++)sum+=frame[i];
    frame[11+2*n]=(127-(sum&127))&127;
    if(!b126_receive(&recv,&backend,idle,chord,frame,12+2*n,&ans))return -2;
    len=b126_reply(&ans,response,sizeof(response));
    if(len!=(ans.with_data?79u:15u)||response[4]!=5u||
       response[len-1]!=0xf7)return -3;
    sum=0u;for(i=1u;i<len-1;i++)sum+=response[i];
    if((sum&127)!=127)return -4;
    return ans.status;
}
static void enc32(uint8_t*b,uint32_t a,uint32_t c){
    unsigned i;
    for(i=0;i<4;i++){b[i]=(uint8_t)(a>>(8*i));b[i+4]=(uint8_t)(c>>(8*i));}
}
static void ensure(int cond,const char*why){
    if(!cond){fprintf(stderr,"FAIL B126: %s\n",why);exit(1);}
}
static void update_sector(unsigned sector,uint8_t pattern){
    uint8_t params[8],chunk[32];uint32_t oldsum,news;unsigned idx;
    uint8_t newbuf[4096];
    memset(newbuf,pattern,sizeof(newbuf));
    oldsum=b126_crc32(0,nor+4096*sector,4096u);
    news=b126_crc32(0,newbuf,4096u);
    enc32(params,oldsum,news);
    ensure(step(B126_SELECT,712,sector,0,params,8,1,0)==B126_ACCEPT,
           "select guarded physical NOR sector");
    ensure(step(B126_SELECT,712,sector,0,params,8,1,0)==B126_ACCEPT,
           "lost erase ACK cannot erase twice");
    ensure(step(B126_DATA,712,sector,1,chunk,32,1,0)==B126_ORDER,
           "out of order first chunk refused");
    for(idx=0u;idx<128u;idx++){
        memset(chunk,pattern,sizeof(chunk));
        ensure(step(B126_DATA,712,sector,idx,chunk,32,1,0)==B126_ACCEPT,
               "serial 32-byte program chunk accepted");
        if(idx==10u){
            ensure(step(B126_DATA,712,sector,idx,chunk,32,1,0)==B126_ACCEPT,
                   "lost acknowledgement identical resend");
            chunk[0]^=1;
            ensure(step(B126_DATA,712,sector,idx,chunk,32,1,0)==B126_CRC,
                   "changed resend refused");
        }
    }
    ensure(step(B126_SEAL,712,sector,0,NULL,0,1,0)==B126_VERIFIED,
           "readback must validate entire 4KiB sector");
    ensure(step(B126_SEAL,712,sector,0,NULL,0,1,0)==B126_VERIFIED,
           "lost SEAL ACK must not write/erase again");
}
int main(void){
    uint8_t payload[4];uint32_t origcrc;
    memset(nor,0x33,sizeof(nor));
    origcrc=b126_crc32(0,nor,sizeof(nor));
    payload[0]=origcrc;payload[1]=origcrc>>8;
    payload[2]=origcrc>>16;payload[3]=origcrc>>24;
    ensure(b126_allowed(2u,17u) && b126_allowed(2u,18u) &&
           !b126_allowed(2u,16u)&&!b126_allowed(2u,19u),
           "physical pad02 maps to voice6 sectors 0x6B000/0x6C000");
    ensure(!b126_allowed(0u,0u)&&!b126_allowed(17u,1u),
           "key bounds");
    ensure(step(B126_CAPS,712,0,0,NULL,0,1,0)==B126_OK,
           "caps");
    ensure(step(B126_BEGIN,712,2,0,payload,4,1,0)==B126_LOCKED,
           "physical HOME+SELECT compulsory");
    ensure(step(B126_BEGIN,712,2,0,payload,4,1,1)==B126_ACCEPT,
           "begin with validated old bank");
    ensure(unmounted==1,"immutable factory ROM fallback engaged before erase");
    ensure(step(B126_BEGIN,712,2,0,payload,4,1,0)==B126_ACCEPT,
           "lost BEGIN ACK retry needs no second physical confirmation");
    ensure(unmounted==1,"BEGIN retry cannot unmount twice");
    ensure(step(B126_SELECT,712,16,0,(uint8_t[8]){0},8,1,0)==B126_LOCKED,
           "cannot select other drum audio sector");
    ensure(step(B126_VERIFY,712,0,0,NULL,0,1,0)==B126_ORDER,
           "cannot commit before sectors");
    update_sector(17u,0xA1u);
    ensure(step(B126_SELECT,712,1,0,(uint8_t[8]){0},8,1,0)==B126_LOCKED,
           "metadata 2 cannot precede metadata 1");
    update_sector(0u,0xB2u);
    update_sector(1u,0xC3u);
    ensure(erases==3u&&programs==384u,"only three 4KiB erased / 384 x 32-byte programs");
    ensure(step(B126_VERIFY,712,0,0,NULL,0,1,0)==B126_VERIFIED,
           "final whole-bank and JLFS callback verified");
    ensure(final_called==1u,"final callback once");
    ensure(step(B126_READ,17,0,0,NULL,0,1,0)==B126_ACCEPT,
           "read-only access should remain independent"); /* sector 17 invalid? */
    printf("PASS B126 0x05 real-address protocol / 384 raw programs / 3 guarded erases\n");
    return 0;
}
