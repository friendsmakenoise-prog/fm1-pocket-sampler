/* Stage AV: ONE receiver for phrase A/B/C. Reads the established nibble-encoded
 * BBX1 stream; the platform alone supplies trusted blankness/backup authority.
 * This is a protocol adapter, NOT an approval to erase any physical flash. */
#include "bbav_bbx1_abc.h"
#include <stddef.h>
static uint32_t read32(const uint8_t *p){return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
static void reset(bbav_bbx1 *s){bbau_abort(&s->upload);s->started=0u;s->verified=0u;}
int bbav_bbx1_receive(bbav_bbx1 *s,const bbau_io *io,const uint8_t *p,uint32_t n,
 uint32_t ms,int idle,int blank,int backup_attested,int explicit_replace_anyway,
 bba_reply *a){
 uint32_t i,sum=0u,index,count;uint16_t nonce;uint8_t op,slot,data[32];int rc;
 if(!s||!p||!a||n<4u||p[0]!=0x7du||p[1]!=0x42u||p[2]!=0x42u||p[3]!=0x02u)return 0;
 a->op=a->slot=0u;a->nonce=a->index=0u;a->status=BBA_R_BAD;
 if(n<12u||n>BBA_MAX_FRAME)return 1;
 op=p[4];nonce=(uint16_t)(p[5]|(uint16_t)p[6]<<7u);
 slot=p[7];index=(uint32_t)p[8]|(uint32_t)p[9]<<7u;count=p[10];
 a->op=op;a->nonce=nonce;a->index=(uint16_t)index;a->slot=slot;
 if(slot>=BBAU_SLOTS||op<0x10u||op>0x15u||count>32u||
    n!=12u+count*2u||(op==0x11u&&count!=27u)||
    (op==0x12u&&count!=32u)||
    (op!=0x11u&&op!=0x12u&&count!=0u))return 1;
 for(i=0;i<n;i++){if(p[i]>127u)return 1;sum+=p[i];}
 if((sum&127u)!=127u)return 1;
 for(i=0u;i<count;i++){
  if(p[11u+i*2u]>15u||p[12u+i*2u]>15u)return 1;
  data[i]=(uint8_t)((p[11u+i*2u]<<4u)|p[12u+i*2u]);
 }
 if(s->started&&(uint32_t)(ms-s->last_ms)>BBA_TIMEOUT_MS)reset(s);
 if(op==0x10u){a->status=BBA_R_OK;return 1;}
 if(op==0x15u){reset(s);a->status=BBA_R_ACCEPT;return 1;}
 if(!idle){a->status=BBA_R_BUSY;return 1;}
 if(op==0x11u){
  if(s->started){a->status=BBA_R_BUSY;return 1;}
  if(index||read32(data)!=BBA_AUDIO||data[24]!=(BBA_SAMPLE_RATE&255u)||
     data[25]!=(BBA_SAMPLE_RATE>>8u)||data[26]!=BBA_CODEC_ULAW)return 1;
  rc=bbau_begin(&s->upload,io,slot,read32(data),read32(data+4),idle,blank,
                backup_attested,explicit_replace_anyway);
  if(rc){a->status=rc==BBAU_LOCKED?BBA_R_LOCKED:BBA_R_BAD;return 1;}
  s->nonce=nonce;s->slot=slot;s->last_ms=ms;s->started=1u;s->verified=0u;
  a->status=BBA_R_ACCEPT;return 1;
 }
 if(!s->started||s->nonce!=nonce||s->slot!=slot){a->status=BBA_R_SESSION;return 1;}
 if(op==0x12u){
  if(s->verified||index!=s->upload.offset/32u){a->status=BBA_R_ORDER;return 1;}
  rc=bbau_write(&s->upload,data,32u);
  if(rc){reset(s);a->status=BBA_R_BAD;return 1;}
  s->last_ms=ms;a->status=BBA_R_ACCEPT;return 1;
 }
 if(op==0x13u){
  if(s->upload.offset!=BBA_AUDIO||s->upload.actual_crc!=s->upload.expected_crc){a->status=BBA_R_CRC;return 1;}
  s->verified=1u;s->last_ms=ms;a->status=BBA_R_VERIFIED;return 1;
 }
 if(op==0x14u){
  if(!s->verified){a->status=BBA_R_ORDER;return 1;}
  rc=bbau_commit(&s->upload);
  a->status=rc==BBAU_OK?BBA_R_VERIFIED:BBA_R_CRC;
  reset(s);return 1;
 }
 return 1;
}
