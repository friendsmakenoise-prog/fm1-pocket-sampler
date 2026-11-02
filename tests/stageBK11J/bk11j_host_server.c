/* SPDX-License-Identifier: GPL-3.0-only
 * Host-only 0x04 protocol server; synthetic NOR at address 0x30000000.
 * Hexadecimal requests from stdin; replies printed as hexadecimal only.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "bk11j_wire.h"
static uint8_t nor[8192];static unsigned erases,programs,invalidations;
static int sim_read(void*ctx,uint32_t addr,uint8_t *dst,uint32_t n){
    (void)ctx;
    if(addr<0x30000000u||addr-0x30000000u>8192u||n>8192u-(addr-0x30000000u))return -1;
    memcpy(dst,nor+(addr-0x30000000u),n);return 0;
}
static int sim_erase(void*ctx,uint32_t addr){
    (void)ctx;
    if(addr!=0x30000000u && addr!=0x30001000u)return -1;
    memset(nor+(addr-0x30000000u),0xff,4096);erases++;return 0;
}
static int sim_prog(void*ctx,uint32_t addr,const uint8_t *src,uint32_t n){
    unsigned i;(void)ctx;
    if(n!=256||addr<0x30000000u||addr-0x30000000u>8192u||n>8192u-(addr-0x30000000u))return -1;
    for(i=0;i<n;i++)if((nor[addr-0x30000000u+i]&src[i])!=src[i])return -1;
    for(i=0;i<n;i++)nor[addr-0x30000000u+i]&=src[i];
    programs++;return 0;
}
static int sim_dismount(void*ctx){(void)ctx;invalidations++;return 0;}
static unsigned decode_hex(const char*hex,uint8_t*out,unsigned cap){
    unsigned n=0u;
    while(hex[0]&&hex[0]!='\n'&&hex[0]!='\r'){
        unsigned a,b;if(n>=cap)return 0;
        if(sscanf(hex,"%1x%1x",&a,&b)!=2)return 0;
        out[n++]=(uint8_t)(a*16u+b);hex+=2;
    }
    return n;
}
int main(int argc,char**argv){
    char input[190];uint8_t req[BK11J_MAX_RX],reply[BK11J_MAX_TX];unsigned i;
    bk11j_receiver receiver={0};
    bk11i_flash flash={0,0x30000000u,nor,sim_read,sim_erase,sim_prog,sim_dismount,1};
    bk11j_permission permission={1,1,1,1};
    (void)argc;(void)argv;memset(nor,0xff,sizeof nor);
    while(fgets(input,sizeof input,stdin)){
        unsigned n;size_t length;bk11j_reply ack;
        if(!strncmp(input,"QUIT",4))return (erases==2u && programs==32u && invalidations==1u)?0:13;
        n=decode_hex(input,req,sizeof req);
        if(n==0u||bk11j_receive(&receiver,&flash,&permission,req,n,&ack)!=1)return 2;
        length=bk11j_encode_reply(&ack,reply,sizeof reply);
        if(length==0u)return 3;
        for(i=0;i<length;i++){printf("%02x",reply[i]);}
        putchar('\n');fflush(stdout);
    }
    return 4;
}
