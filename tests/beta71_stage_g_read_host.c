/* C11 freestanding host proof for all 512 legal read chunks and rejection. */
#include <stdint.h>
#include <stddef.h>
static uint8_t physical[0x4000],request_bytes[10],last_answer[79];
static uint32_t address,nread,read_calls,done_calls,send_calls,irq_calls;
static uint8_t flash_ok=1,bb430_seq_running;
static struct {uint8_t active;} bb40_preview;
static struct {uint32_t notes;} fm1_in;
static uint8_t idle=1,read_fail;
static int ota_frame_get(const uint8_t **p,uint32_t *n){*p=request_bytes;*n=10u;return 1;}
static void ota_frame_done(void){done_calls++;}
static uint32_t irq_save(void){irq_calls++;return 0;}
static void irq_restore(uint32_t n){(void)n;irq_calls++;}
static int bb40_audio_idle(void){return idle;}
static int ota_fread(uint32_t off,void *dst,uint32_t n){
 uint32_t i;uint8_t *d=(uint8_t *)dst;
 address=off;nread=n;read_calls++;
 if(read_fail)return -1;
 if(off<0x93000u||n!=32u||off>0x97000u-n)return -1;
 for(i=0;i<n;i++)d[i]=physical[off-0x93000u+i];
 return 0;
}
static int ota_wire_send(const uint8_t *b,uint32_t n){
 uint32_t i;if(n!=79u)return -1;send_calls++;
 for(i=0;i<n;i++)last_answer[i]=b[i];
 return 0;
}
#include "bb71g_gap_read.c"
static int invoke(uint32_t page,uint32_t chunk){
 uint32_t i,sum=0;
 for(i=0;i<10;i++)request_bytes[i]=0;
 request_bytes[0]=0x7D;request_bytes[1]=0x42;request_bytes[2]=0x42;
 request_bytes[3]=1;request_bytes[4]=5;request_bytes[5]=27;request_bytes[6]=13;
 request_bytes[7]=(uint8_t)(page&127u);request_bytes[8]=(uint8_t)((page>>7u)&127u);
 request_bytes[9]=(uint8_t)chunk;
 if(bb71g_gap_service()!=1u)return -1;
 if(last_answer[0]!=0xF0u||last_answer[5]!=0x45u||last_answer[78]!=0xF7u)return -2;
 if(last_answer[6]!=27 || last_answer[7]!=13)return -3;
 for(i=1;i<78;i++){if(last_answer[i]&0x80u)return -4;sum+=last_answer[i];}
 if((sum&127u)!=127u)return -5;
 return 0;
}
int main(void){uint32_t i,j,reads;uint8_t b;
 for(i=0;i<sizeof(physical);i++)physical[i]=(uint8_t)((i*109u+i/7u)^0xDAu);
 for(i=0;i<512;i++){
  if(invoke(i/8,i%8))return 1;
  if(last_answer[11]!=0u||last_answer[12]!=1u)return 2;
  if(address!=0x93000u+i*32u||nread!=32u)return 3;
  for(j=0;j<32;j++){
   b=(uint8_t)((last_answer[13+2*j]<<4u)|last_answer[14+2*j]);
   if(b!=physical[i*32u+j])return 4;
  }
 }
 if(read_calls!=512u || irq_calls!=1024u||done_calls!=512u||send_calls!=512u)return 5;
 reads=read_calls;
 request_bytes[8]=0;request_bytes[7]=64;request_bytes[9]=0;
 if(bb71g_gap_service()!=0u || read_calls!=reads)return 6;
 request_bytes[7]=63;request_bytes[9]=8;
 if(bb71g_gap_service()!=0u||read_calls!=reads)return 7;
 bb430_seq_running=1;
 if(invoke(0,0) || last_answer[11]!=2u||read_calls!=reads)return 8;
 bb430_seq_running=0;flash_ok=0;
 if(invoke(0,0)||last_answer[11]!=1u||read_calls!=reads)return 9;
 flash_ok=1;read_fail=1;
 if(invoke(0,0)||last_answer[11]!=3u||read_calls!=reads+1u)return 10;
 return 0;
}
