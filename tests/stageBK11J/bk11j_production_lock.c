/* Production macro UNSET: even forged synthetic address and all approvals
 * must not cause any read, invalidate, erase or program callback. */
#include <stdint.h>
#include <string.h>
#include "bk11j_wire.h"
static unsigned calls;
static int rd(void*c,uint32_t a,uint8_t*d,uint32_t n){(void)c;(void)a;(void)d;(void)n;calls++;return -1;}
static int er(void*c,uint32_t a){(void)c;(void)a;calls++;return -1;}
static int wr(void*c,uint32_t a,const uint8_t*d,uint32_t n){(void)c;(void)a;(void)d;(void)n;calls++;return -1;}
static int inv(void*c){(void)c;calls++;return -1;}
static unsigned frame(uint8_t*b,unsigned op,unsigned count){
    unsigned i,n=11u+count*2u,sum=0u;
    b[0]=0x7d;b[1]=0x42;b[2]=0x42;b[3]=0x04;
    b[4]=(uint8_t)op;b[5]=1;b[6]=0;b[7]=0;b[8]=0;b[9]=0;b[10]=(uint8_t)count;
    for(i=11;i<n;i++)b[i]=0;
    for(i=0;i<n;i++){sum+=b[i];}
    b[n]=(uint8_t)((127u-(sum&127u))&127u);
    return n+1u;
}
int main(void){
    uint8_t req[76],out[79],fake[8192]={0};unsigned n;bk11j_reply reply;
    bk11j_receiver state={0};bk11j_permission perm={1,1,1,1};
    bk11i_flash flash={0,0x30000000u,fake,rd,er,wr,inv,1};
    n=frame(req,BK11J_CAPS,0);
    if(bk11j_receive(&state,&flash,&perm,req,n,&reply)!=1||reply.status!=BK11J_LOCKED)return 1;
    n=frame(req,BK11J_BEGIN,4);
    if(bk11j_receive(&state,&flash,&perm,req,n,&reply)!=1||reply.status!=BK11J_LOCKED)return 2;
    if(bk11j_encode_reply(&reply,out,sizeof(out))!=15u)return 3;
    n=frame(req,BK11J_READ_BEGIN,0);
    if(bk11j_receive(&state,&flash,&perm,req,n,&reply)!=1||reply.status!=BK11J_LOCKED)return 4;
    if(calls!=0u)return 5;
    req[3]=0x03;
    if(bk11j_receive(&state,&flash,&perm,req,n,&reply)!=0)return 6;
    return 0;
}
