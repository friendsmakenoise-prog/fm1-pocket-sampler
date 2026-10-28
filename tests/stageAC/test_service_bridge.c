/* Test the actual application shim around the pre-existing OTA USB API. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static const uint8_t *frame;
static uint32_t frame_len,read_count,done_count,sent_count;
static uint8_t last_wire[32];
static uint32_t current_ms=100;
static uint8_t bb430_seq_running;
static struct {uint8_t active;} bb40_preview;
static struct {uint32_t notes;} fm1_in;
static int bb40_audio_idle(void){return 1;}
static uint32_t bb_ms(void){return current_ms;}
static int ota_frame_get(const uint8_t **p,uint32_t *n){
 if(!frame_len)return 0;*p=frame;*n=frame_len;read_count++;return 1;
}
static void ota_frame_done(void){frame_len=0;done_count++;}
static int ota_wire_send(const uint8_t *wire,uint32_t n){
 if(n!=15u)return -1;memcpy(last_wire,wire,n);sent_count++;return 0;
}
#include "../../hardware/ac791n/project/bbx_receipt_service.c"
static uint8_t chksum(const uint8_t *p,uint32_t n){uint32_t i,s=0;for(i=0;i<n;i++)s+=p[i];return (uint8_t)((127u-(s&127u))&127u);}
int main(void){
 uint8_t caps[12]={0x7d,0x42,0x42,0x02,0x10,0x0b,0,0,0,0,0,0};
 uint8_t foreign[]={0x7d,0x42,0x42,0x01,0x01,0,0};
 frame=foreign;frame_len=sizeof foreign;
 if(bbx_receipt_service()!=0u||done_count||sent_count)return 1;
 caps[11]=chksum(caps,11);
 frame=caps;frame_len=sizeof caps;
 if(bbx_receipt_service()!=1u||done_count!=1u||sent_count!=1u)return 2;
 if(last_wire[0]!=0xF0u||last_wire[5]!=0x60u||last_wire[6]!=0x10u||
    last_wire[12]!=BBX_R_OK||last_wire[14]!=0xF7u)return 3;
 uint32_t sum=0,i;for(i=1;i<14;i++)sum+=last_wire[i];if((sum&127u)!=127u)return 4;
 /* Asset ACTIVATE must never mutate the engine or return an OK code. */
 uint8_t act[12]={0x7d,0x42,0x42,0x02,0x14,0x0b,0,0,0,0,0,0};
 act[11]=chksum(act,11);frame=act;frame_len=sizeof act;
 if(bbx_receipt_service()!=1u||last_wire[12]!=BBX_R_LOCKED||sent_count!=2u)return 5;
 puts("PASS: real USB service consumes BBX1, preserves legacy traffic, sends valid ACK and locks ACTIVATE");
 return 0;
}
