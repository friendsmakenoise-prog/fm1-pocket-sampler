
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static int flash_ok,bb430_seq_running;
static struct {int active;} bb40_preview;
static struct {uint32_t notes;} fm1_in;
static int audio_idle,read_fail,reads,irq_enters,irq_exits,done_count,sends;
static const uint8_t *request; static uint32_t request_len;
static uint8_t packet[300];static uint32_t packet_len;
static int ota_frame_get(const uint8_t **p,uint32_t *n){*p=request;*n=request_len;return 1;}
static void ota_frame_done(void){done_count++;}
static int bb40_audio_idle(void){return audio_idle;}
static uint32_t irq_save(void){irq_enters++;return 13u;}
static void irq_restore(uint32_t i){if(i!=13) __builtin_trap();irq_exits++;}
static int ota_fread(uint32_t off,uint8_t *buf,uint32_t n){
  uint32_t i;reads++;
  if (read_fail)return 1;
  for(i=0;i<n;i++)buf[i]=(uint8_t)((i*37u+off/256u+((i%17u)==0u?255u:0u))&255u);
  return 0;
}
static void bb694_put_u32_7(uint8_t *p,uint32_t v){for(int i=0;i<5;i++)p[i]=(uint8_t)((v>>(7*i))&127);}
static int ota_wire_send(const uint8_t *p,uint32_t n){memcpy(packet,p,n);packet_len=n;sends++;return 1;}
#define BB697_REQUEST_LEN 8u
#define BB697_RESPONSE_LEN 20u
#define BB697_READ_LEN 32u
#define BB698_REQUEST_LEN 10u
#define BB698_RESPONSE_LEN 24u
#define BB698_READ_BYTES 256u
#define BB698_PAGES_PER_SLOT 320u
#define BB699_REQUEST_LEN 8u
#define BB699_RESPONSE_LEN 22u
#define BB699_READ_BYTES 256u
static __attribute__((noinline,used)) uint32_t bb697_probe_service(void)
{
    const uint8_t *p;
    uint32_t n,i,off,sum,irq,fnv=2166136261u;
    uint8_t buf[BB697_READ_LEN],wire[BB697_RESPONSE_LEN];
    uint8_t site,nonceL,nonceH,status=0u,ff=0u,zeros=0u;
    if(!ota_frame_get(&p,&n))return 0u;
    /* All nonmatching packets still reach original OTA/identity service. */
    if(n!=BB697_REQUEST_LEN || p[0]!=0x7Du || p[1]!=0x42u ||
       p[2]!=0x42u || p[3]!=0x01u || p[4]!=0x02u ||
       p[5]>=0x80u || p[6]>=0x80u || p[7]>=3u)return 0u;
    site=p[7];nonceL=p[5];nonceH=p[6];
    /* Source-level fixed addresses, all within declared VM, outside OTA. */
    off=site==0u?0x000A0000u:(site==1u?0x000B4000u:0x000C8000u);
    ota_frame_done();
    /* Refuse to touch physical flash if identity unknown or performance active. */
    if(!flash_ok)status=1u;
    else if(bb430_seq_running || bb40_preview.active || fm1_in.notes ||
            !bb40_audio_idle())status=2u;
    else {
        /* fl_read_ram requires IRQs disabled whenever the SFC/XIP is offline.
         * The 32-byte buffer is on the stack (RAM) and IRQs are restored
         * only AFTER the SFC hardware has returned to its previous mode. */
        irq=irq_save();
        if(ota_fread(off,buf,BB697_READ_LEN)!=0)status=3u;
        irq_restore(irq);
    }
    if(status==0u){
        for(i=0u;i<BB697_READ_LEN;i++){
            if(buf[i]==0xFFu)ff++;
            if(buf[i]==0u)zeros++;
            fnv=(fnv^(uint32_t)buf[i])*16777619u;
        }
    }else fnv=0u;
    wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;
    wire[4]=0x01u;wire[5]=0x42u;
    /* Response contains only 7-bit MIDI data bytes, no sampled raw flash. */
    wire[6]=nonceL;wire[7]=nonceH;wire[8]=site;
    wire[9]=status;wire[10]=(uint8_t)(flash_ok!=0u);
    wire[11]=ff;wire[12]=zeros;
    bb694_put_u32_7(wire+13u,fnv);
    sum=0u;
    for(i=1u;i<18u;i++)sum+=wire[i];
    wire[18]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);
    wire[19]=0xF7u;
    (void)ota_wire_send(wire,BB697_RESPONSE_LEN);
    return 1u;
}
static __attribute__((noinline,used)) uint32_t bb698_scan_service(void)
{
    const uint8_t *p;
    uint32_t n, page, off, i, sum, irq, fnv=2166136261u;
    uint32_t ff=0u, zeros=0u;
    uint8_t slot,nonceL,nonceH,status=0u;
    uint8_t buf[BB698_READ_BYTES], wire[BB698_RESPONSE_LEN];
    if(!ota_frame_get(&p,&n))return 0u;
    /* Unknown / malformed requests still follow the existing OTA router. */
    if(n!=BB698_REQUEST_LEN || p[0]!=0x7Du || p[1]!=0x42u ||
       p[2]!=0x42u || p[3]!=0x01u || p[4]!=0x03u ||
       p[5]>=0x80u || p[6]>=0x80u || p[7]>=3u ||
       p[8]>=0x80u || p[9]>=0x80u)return 0u;
    page=(uint32_t)p[8] | ((uint32_t)p[9]<<7u);
    if(page>=BB698_PAGES_PER_SLOT)return 0u;
    slot=p[7];nonceL=p[5];nonceH=p[6];
    off=(slot==0u?0x000A0000u:(slot==1u?0x000B4000u:0x000C8000u))
        + page*BB698_READ_BYTES;
    ota_frame_done();
    if(!flash_ok)status=1u;
    else if(bb430_seq_running || bb40_preview.active || fm1_in.notes ||
            !bb40_audio_idle())status=2u;
    else {
        /* Original SLOOP fl_read_ram() requires IRQs disabled during SFC/XIP
         * ownership. Buffer and stack are in RAM; cap to one 256-byte page. */
        irq=irq_save();
        if(ota_fread(off,buf,BB698_READ_BYTES)!=0)status=3u;
        irq_restore(irq);
    }
    if(status==0u){
        for(i=0u;i<BB698_READ_BYTES;i++){
            if(buf[i]==0xFFu)ff++;
            if(buf[i]==0u)zeros++;
            fnv=(fnv^(uint32_t)buf[i])*16777619u;
        }
    }else fnv=0u;
    wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;
    wire[4]=0x01u;wire[5]=0x43u;
    wire[6]=nonceL;wire[7]=nonceH;wire[8]=slot;
    wire[9]=(uint8_t)(page&0x7Fu);wire[10]=(uint8_t)((page>>7u)&0x7Fu);
    wire[11]=status;wire[12]=(uint8_t)(flash_ok!=0u);
    wire[13]=(uint8_t)(ff&0x7Fu);wire[14]=(uint8_t)((ff>>7u)&0x7Fu);
    wire[15]=(uint8_t)(zeros&0x7Fu);wire[16]=(uint8_t)((zeros>>7u)&0x7Fu);
    bb694_put_u32_7(wire+17u,fnv);
    sum=0u;
    for(i=1u;i<22u;i++)sum+=wire[i];
    wire[22]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);
    wire[23]=0xF7u;
    (void)ota_wire_send(wire,BB698_RESPONSE_LEN);
    return 1u;
}
static __attribute__((noinline,used)) uint32_t bb699_control_service(void)
{
    const uint8_t *p;
    uint32_t n,off,i,irq,fnv=2166136261u,sum,ff=0u,zero=0u;
    uint8_t site,nonceL,nonceH,status=0u;
    uint8_t buf[BB699_READ_BYTES],wire[BB699_RESPONSE_LEN];
    if(!ota_frame_get(&p,&n))return 0u;
    if(n!=BB699_REQUEST_LEN || p[0]!=0x7Du || p[1]!=0x42u ||
       p[2]!=0x42u || p[3]!=0x01u || p[4]!=0x04u ||
       p[5]>=0x80u || p[6]>=0x80u || p[7]>=2u)return 0u;
    site=p[7];nonceL=p[5];nonceH=p[6];
    off=(site==0u?0x00004000u:0x00005000u);
    ota_frame_done();
    if(!flash_ok)status=1u;
    else if(bb430_seq_running || bb40_preview.active || fm1_in.notes ||
            !bb40_audio_idle())status=2u;
    else {
        irq=irq_save();
        if(ota_fread(off,buf,BB699_READ_BYTES)!=0)status=3u;
        irq_restore(irq);
    }
    if(status==0u){
        for(i=0u;i<BB699_READ_BYTES;i++){
            if(buf[i]==0xFFu)ff++;
            if(buf[i]==0u)zero++;
            fnv=(fnv^(uint32_t)buf[i])*16777619u;
        }
    }else fnv=0u;
    wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;
    wire[4]=0x01u;wire[5]=0x44u;
    wire[6]=nonceL;wire[7]=nonceH;wire[8]=site;
    wire[9]=status;wire[10]=(uint8_t)(flash_ok!=0u);
    wire[11]=(uint8_t)(ff&0x7Fu);wire[12]=(uint8_t)((ff>>7u)&0x7Fu);
    wire[13]=(uint8_t)(zero&0x7Fu);wire[14]=(uint8_t)((zero>>7u)&0x7Fu);
    bb694_put_u32_7(wire+15u,fnv);
    sum=0u;
    for(i=1u;i<20u;i++)sum+=wire[i];
    wire[20]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);
    wire[21]=0xF7u;
    (void)ota_wire_send(wire,BB699_RESPONSE_LEN);
    return 1u;
}

int main(void){
 uint8_t q[16];int which,mode,caseid;
 for(which=0;which<3;which++)for(mode=0;mode<5;mode++)for(caseid=0;caseid<5;caseid++){
   memset(q,0,sizeof(q));q[0]=0x7d;q[1]=0x42;q[2]=0x42;q[3]=1;
   q[4]=(uint8_t)(which+2);q[5]=3;q[6]=5;q[7]=0;
   request_len=(which==1)?10u:8u;request=q;
   if(which==1){q[7]=caseid%3;q[8]=(uint8_t)(caseid*21);q[9]=0;}
   else q[7]=(uint8_t)(caseid%(which==0?3:2));
   if(mode==4)q[4]=0x20;
   flash_ok=mode!=1;bb430_seq_running=mode==2;bb40_preview.active=0;
   fm1_in.notes=0;audio_idle=1;read_fail=mode==3;
   reads=irq_enters=irq_exits=done_count=sends=0;packet_len=0;
   int consumed=(which==0?bb697_probe_service():which==1?bb698_scan_service():bb699_control_service());
   printf("%d %d %d consumed%d read%d irq%d/%d done%d sends%d len%u:",which,mode,caseid,consumed,reads,irq_enters,irq_exits,done_count,sends,(unsigned)packet_len);
   for(uint32_t k=0;k<packet_len;k++)printf("%02x",packet[k]);puts("");
 }
 return 0;
}
