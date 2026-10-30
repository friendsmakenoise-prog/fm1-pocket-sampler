/* Host-only compilation of the SAME review firmware service include.
 * The stubbed platform never reaches a device or real NOR flash. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "stageaw_crc_job.h"
#include "bbav_bbx1_abc.h"
static uint8_t bba_a_valid,bbau_bc_valid[2],flash_ok,recovery_mode;
static uint8_t bb430_seq_running;
static struct {uint8_t active;} bb40_preview;
static struct {uint8_t notes;} fm1_in;
static stageaw_crc_job stageaw_boot;
static unsigned ticks,calls,wire_sent;static uint8_t frame[80],reply[15];
static uint32_t frame_len;
static int state_ready;
#define T(x) do{if(!(x)){fprintf(stderr,"Stage AY bridge FAIL line %u: %s\n",(unsigned)__LINE__,#x);exit(4);}}while(0)
static int bb40_audio_idle(void){return 1;}
static uint32_t fake_ms=100u;
static uint32_t bb_ms(void){return fake_ms;}
static int stageaw_xip_read(void*ctx,uint32_t off,uint8_t*d,uint32_t n){(void)ctx;(void)off;(void)d;(void)n;return -1;}
static void __attribute__((used)) stageaw_validation_tick(void){ticks++;}
static int ota_frame_get(const uint8_t **p,uint32_t *n){if(!state_ready)return 0;*p=frame;*n=frame_len;return 1;}
static void ota_frame_done(void){state_ready=0;calls++;}
static int ota_wire_send(const uint8_t *w,uint32_t n){T(n==15u);memcpy(reply,w,n);wire_sent++;return 0;}
#include "stageay_storage_bridge.c"
static void make(uint8_t op,uint8_t slot){
 unsigned i,sum=0;memset(frame,0,sizeof(frame));
 frame[0]=0x7d;frame[1]=0x42;frame[2]=0x42;frame[3]=0x02;
 frame[4]=op;frame[5]=14;frame[6]=0;frame[7]=slot;
 for(i=0;i<11;i++)sum+=frame[i];
 frame[11]=(uint8_t)((127u-(sum&127u))&127u);
 frame_len=12u;state_ready=1;
}
static uint16_t ix(void){return (uint16_t)(reply[10]|((uint16_t)reply[11]<<7));}
int main(void){
 unsigned uptime,oldwire;
 uint8_t dummy[64]={0};
 flash_ok=1;stageaw_boot.slot=0;
 bba_a_valid=0;bbau_bc_valid[0]=bbau_bc_valid[1]=0;
 for(uptime=0u;uptime<90001u;uptime+=3000u){
  fake_ms=uptime;
  T(bbx_receipt_service()==0u&&ticks==0u);
  T(stageaw_xip_read(0,0x80400u,dummy,sizeof dummy)==-1);
  T(stageaw_xip_read(0,0x5a400u,dummy,sizeof dummy)==-1);
  T(stageaw_xip_read(0,0x6d400u,dummy,sizeof dummy)==-1);
 }
 make(0x18u,0u);T(bbx_receipt_service()==1u);
 T(reply[6]==0x18u&&reply[12]==BBA_R_LOCKED);
 make(0x17u,0u);T(bbx_receipt_service()==1u);
 T(reply[6]==0x17u&&ix()==0u&&reply[12]==BBA_R_LOCKED);
 make(0x16u,0u);T(bbx_receipt_service()==1u);
 T(reply[6]==0x16u&&ix()==0u);
 T(wire_sent==3u&&calls==3u);
 /* A plausible upload BEGIN is refused. Physical erase/program never succeeds. */
 make(0x11u,0u);T(bbx_receipt_service()==1u);T(reply[12]==BBA_R_BAD);
 T(stageaw_storage.write_authorised==0u);
 T(stageaw_locked_erase(0,0x80000u)!=0);
 T(stageaw_locked_program(0,0x80000u,frame,1)!=0);
 oldwire=wire_sent;recovery_mode=1;
 for(uptime=0u;uptime<50000u;uptime+=10000u){
  fake_ms=uptime;
  T(bbx_receipt_service()==0u&&ticks==0u&&wire_sent==oldwire);
 }
 recovery_mode=0;flash_ok=0;
 T(bbx_receipt_service()==0u&&ticks==0u);
 printf("STAGE AY real bridge harness PASS: zero sample XIP reads, zero CRC ticks at any uptime, read-only status and hard-write lock\n");
 return 0;
}
