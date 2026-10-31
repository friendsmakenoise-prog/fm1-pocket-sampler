/* GPL-3.0-only. New BBX2 (0x03) one-copy A/B/C upload + readback core.
 * This cannot be reached by old receipt-only BBX1 (0x02) Companion buttons.
 * No device hardware adapter is provided in Stage BG. */
#include "stagebg_wire.h"
static int same(const uint8_t*a,const uint8_t*b,unsigned n){unsigned i;uint8_t d=0;for(i=0;i<n;i++)d|=a[i]^b[i];return !d;}
static void copy(uint8_t*d,const uint8_t*s,unsigned n){unsigned i;for(i=0;i<n;i++)d[i]=s[i];}
static uint32_t le32(const uint8_t *p){return (uint32_t)p[0]|(uint32_t)p[1]<<8u|(uint32_t)p[2]<<16u|(uint32_t)p[3]<<24u;}
static uint8_t status_of(int rc){switch(rc){case BF_OK:return BG_ACCEPT;case BF_LOCKED:return BG_LOCKED;
 case BF_BUSY:return BG_BUSY;case BF_ORDER:return BG_ORDER;case BF_CRC:return BG_CRC;
 case BF_NOT_READY:case BF_BLANK:return BG_MISSING;case BF_ERROR:return BG_IO;
 default:return BG_INVALID;}}
static void halt(bg_receiver*r){bf_cancel(&r->upload);r->download.active=0u;r->mode=0u;r->last_write_valid=0u;r->last_read_valid=0u;}
int bg_receive(bg_receiver*r,const bf_store*s,const bg_permission*permission,
 const uint8_t*p,size_t n,bg_reply*a){
 uint8_t op=0,slot=0,count=0,payload[32];uint16_t nonce=0,index=0;
 size_t i;unsigned sum=0;int rc;
 if(!r||!p||!a)return 0;
 if(n<4u||p[0]!=BG_PREFIX_0||p[1]!=BG_PREFIX_1||p[2]!=BG_PREFIX_2||p[3]!=BG_PREFIX_3)return 0;
 *a=(bg_reply){0};a->status=BG_INVALID;
 if(n<12u||n>BG_FRAME_MAX)return 1;
 op=p[4];nonce=(uint16_t)p[5]|((uint16_t)p[6]<<7u);
 slot=p[7];index=(uint16_t)p[8]|((uint16_t)p[9]<<7u);count=p[10];
 a->op=op;a->nonce=nonce;a->slot=slot;a->index=index;
 if(slot>=BF_SLOTS||count>32u||n!=12u+2u*count ||
    (op!=BG_BEGIN&&op!=BG_DATA&&count!=0u)||
    (op==BG_BEGIN&&count!=4u)||(op==BG_DATA&&count!=32u)||
    (op!=BG_DATA&&op!=BG_READ&&index!=0u)||
    op<BG_CAPS||op>BG_READ_END)return 1;
 for(i=0;i<n;i++){if(p[i]>127u)return 1;sum+=p[i];}
 if((sum&127u)!=127u)return 1;
 for(i=0;i<count;i++){uint8_t x=p[11u+i*2u],y=p[12u+i*2u];
   if(x>15u||y>15u)return 1;
   payload[i]=(uint8_t)((x<<4u)|y);}
 if(op==BG_CAPS){a->status=BG_OK;return 1;}
 if(op==BG_ABORT){halt(r);a->status=BG_ACCEPT;return 1;}
 if(!s||!s->read||!permission||!permission->idle){a->status=BG_BUSY;return 1;}
 if(op==BG_BEGIN){
  if(r->mode){a->status=BG_BUSY;return 1;}
  /* Physical confirmation is independent of anything the Mac transmits. */
  if(!permission->device_confirmed||!permission->mac_confirmed||
     !permission->new_project||(!permission->backup_verified&&!permission->replace_anyway)){
   a->status=BG_LOCKED;return 1;
  }
  rc=bf_start(&r->upload,s,slot,nonce,le32(payload),permission->new_project,
     permission->idle,permission->backup_verified,permission->replace_anyway,
     permission->mac_confirmed&&permission->device_confirmed);
  a->status=status_of(rc);
  if(rc==BF_OK){r->mode=1u;r->nonce=nonce;r->slot=slot;r->committed=0u;
    r->last_write_valid=0u;r->last_read_valid=0u;}
  return 1;
 }
 if(op==BG_READ_BEGIN){
  if(r->mode){a->status=BG_BUSY;return 1;}
  rc=bf_readback_begin(&r->download,s,slot);
  a->status=status_of(rc);
  if(rc==BF_OK){r->mode=2u;r->nonce=nonce;r->slot=slot;r->last_read_valid=0u;}
  return 1;
 }
 if(op==BG_COMMIT&&r->committed&&r->committed_nonce==nonce&&r->slot==slot){a->status=BG_VERIFIED;return 1;}
 if(!r->mode||nonce!=r->nonce||slot!=r->slot){a->status=BG_SESSION;return 1;}
 if(op==BG_DATA&&r->mode==1u){
  if(r->last_write_valid&&index==r->last_write_index&&same(payload,r->last_write,32u)){
    a->status=BG_ACCEPT;return 1;/* lost ACK; never write twice */}
  rc=bf_chunk(&r->upload,nonce,index,payload);
  a->status=status_of(rc);
  if(rc==BF_OK){copy(r->last_write,payload,32u);r->last_write_index=index;r->last_write_valid=1u;}
  return 1;
 }
 if(op==BG_VERIFY&&r->mode==1u){rc=bf_verify(&r->upload,nonce);
  a->status=rc==BF_OK?BG_VERIFIED:status_of(rc);return 1;}
 if(op==BG_COMMIT&&r->mode==1u){rc=bf_commit(&r->upload,nonce);
  a->status=rc==BF_OK?BG_VERIFIED:status_of(rc);
  if(rc==BF_OK){r->committed=1u;r->committed_nonce=nonce;r->mode=0u;}
  return 1;}
 if(op==BG_READ&&r->mode==2u){
  if(r->last_read_valid&&index==r->last_read_index){a->status=BG_ACCEPT;
   a->with_audio=1u;copy(a->audio,r->last_read,32u);return 1;}
  rc=bf_readback_chunk(&r->download,index,a->audio);
  a->status=status_of(rc);
  if(rc==BF_OK){a->with_audio=1u;copy(r->last_read,a->audio,32u);
   r->last_read_index=index;r->last_read_valid=1u;}
  return 1;
 }
 if(op==BG_READ_END&&r->mode==2u){rc=bf_readback_finish(&r->download);
  a->status=rc==BF_OK?BG_VERIFIED:status_of(rc);
  r->mode=0u;return 1;}
 a->status=BG_ORDER;return 1;
}
size_t bg_wire_reply(const bg_reply *a,uint8_t*out,size_t cap){
 size_t i,n;unsigned sum=0;
 if(!a||!out)return 0u;
 n=a->with_audio?79u:15u;
 if(cap<n)return 0u;
 out[0]=0xf0u;out[1]=0x7du;out[2]=0x42u;out[3]=0x42u;out[4]=0x03u;
 out[5]=0x60u;out[6]=a->op;
 out[7]=(uint8_t)(a->nonce&127u);out[8]=(uint8_t)(a->nonce>>7u);
 out[9]=a->slot;out[10]=(uint8_t)(a->index&127u);out[11]=(uint8_t)(a->index>>7u);
 out[12]=a->status;
 if(a->with_audio){
  for(i=0;i<32u;i++){out[13u+2u*i]=(uint8_t)(a->audio[i]>>4u);
   out[14u+2u*i]=(uint8_t)(a->audio[i]&15u);}
 }
 for(i=1u;i<n-2u;i++)sum+=out[i];
 out[n-2u]=(uint8_t)((127u-(sum&127u))&127u);out[n-1u]=0xf7u;
 return n;
}
