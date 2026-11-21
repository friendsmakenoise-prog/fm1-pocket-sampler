#include "bbp2_compact.h"
/* Format BBP2:
 * 00 magic "BBP2"; 04 version bbp2_u16=2; 06 header length bbp2_u16=56;
 * 08 decoded BBP1 size bbp2_u32; 12 generation bbp2_u32; 16 decoded BBP1 CRC32;
 * 20 expected bank SHA-256[32] (the LEGACY BBP1 bank identity);
 * 52 section count bbp2_u16; 54 reserved=0.
 * Sections: tag bbp2_u16, decoded_len bbp2_u16, encoded_len bbp2_u16, method u8,
 * reserved u8, then encoded bytes. All numbers LE.
 * 0 RAW; 1 bitmask of nonzero bytes followed by ordered nonzero values;
 * 2 RLE: 0..127 literal length ctl+1 + bytes; 128..191 repeated byte
 * length (ctl&63)+3 + one byte; 192..255 zero bbp2_run (ctl&63)+1.
 * Every section restores exact BBP1 payload. CRC verifies whole original.
 */
static uint16_t bbp2_u16(const uint8_t*p){return (uint16_t)((uint16_t)p[0]|((uint16_t)p[1]<<8));}
static uint32_t bbp2_u32(const uint8_t*p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static void bbp2_w16(uint8_t*p,uint16_t x){p[0]=(uint8_t)x;p[1]=(uint8_t)(x>>8);}
static void bbp2_w32(uint8_t*p,uint32_t x){p[0]=(uint8_t)x;p[1]=(uint8_t)(x>>8);p[2]=(uint8_t)(x>>16);p[3]=(uint8_t)(x>>24);}
static int bbp2_equal(const uint8_t*a,const uint8_t*b,size_t n){size_t i;uint8_t x=0;for(i=0;i<n;i++)x|=(uint8_t)(a[i]^b[i]);return x==0;}
/* volatile store: JieLi's pi32v2 toolchain has no string.h/libc. */
static void bbp2_copy(uint8_t*d,const uint8_t*s,size_t n){volatile uint8_t *v=d;size_t i;for(i=0;i<n;i++)v[i]=s[i];}
static void bbp2_clear(uint8_t*d,size_t n){volatile uint8_t *v=d;size_t i;for(i=0;i<n;i++)v[i]=0;}
static __attribute__((minsize)) int bbp2_overlap(const uint8_t*a,size_t alen,const uint8_t*b,size_t blen){
 /* uintptr_t is available in the AC791N C11 toolchain; avoid overflow. */
 uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
 return alen && blen && ((x<=y && y-x<alen)||(y<x && x-y<blen));
}
static __attribute__((minsize)) uint32_t bbp2_crc_bb1(const uint8_t*p,size_t n){uint32_t c=~0u;size_t i;unsigned j;
 for(i=0;i<n;i++){c^=(i>=16u&&i<20u)?0u:p[i];
  for(j=0;j<8u;j++)c=(c>>1)^(0xedb88320u&(0u-(c&1u)));}
 return ~c;
}
static __attribute__((minsize)) int bbp2_verify_bbp1(const uint8_t*p,size_t n,const uint8_t *bank){
 size_t at,i,j;uint16_t tag,seen[BBP2_MAX_SECTIONS],count;
 if(!p||n<56u||n>BBP2_MAX_BBP1||!bbp2_equal(p,(const uint8_t*)"BBP1",4u)||
    bbp2_u16(p+4u)!=1u||bbp2_u16(p+6u)!=56u||bbp2_u32(p+8u)!=n||bbp2_u16(p+54u)!=0u||
    bbp2_u32(p+16u)!=bbp2_crc_bb1(p,n))return BBP2_INVALID;
 count=bbp2_u16(p+52u);if(!count||count>BBP2_MAX_SECTIONS)return BBP2_INVALID;
 at=56u;
 for(i=0;i<count;i++){
  uint16_t len;
  if(n-at<4u)return BBP2_INVALID;
  tag=bbp2_u16(p+at);len=bbp2_u16(p+at+2u);at+=4u;
  if(!tag||!len||len>n-at)return BBP2_INVALID;
  for(j=0;j<i;j++)if(tag==seen[j])return BBP2_INVALID;
  seen[i]=tag;at+=len;
 }
 if(at!=n)return BBP2_INVALID;
 if(bank&&!bbp2_equal(p+20u,bank,32u))return BBP2_BANK;
 return BBP2_OK;
}
static __attribute__((minsize)) size_t bbp2_count_nonzero(const uint8_t*p,size_t n){size_t i,c=0;for(i=0;i<n;i++)if(p[i])c++;return c;}
static __attribute__((minsize)) size_t bbp2_run(const uint8_t*p,size_t n){size_t k=1;while(k<n&&k<66u&&p[k]==p[0])k++;return k;}
/* Dry-bbp2_run and write share byte-identical decisions. */
static __attribute__((minsize)) size_t bbp2_rle(const uint8_t*p,size_t n,uint8_t*out){
 size_t i=0,o=0;
 while(i<n){size_t k=bbp2_run(p+i,n-i);
  if(p[i]==0u){size_t left=k;while(left){size_t z=left>64u?64u:left;
   if(out)out[o]=(uint8_t)(0xc0u+(z-1u));o++;left-=z;}i+=k;continue;}
  if(k>=3u){if(out){out[o]=(uint8_t)(0x80u+(k-3u));out[o+1u]=p[i];}o+=2u;i+=k;continue;}
  {size_t start=i,lit=0;
   while(i<n&&lit<128u){k=bbp2_run(p+i,n-i);if(p[i]==0u||k>=3u)break;
    i++;lit++;}
   if(!lit)return (size_t)-1;
   if(out){out[o]=(uint8_t)(lit-1u);bbp2_copy(out+o+1u,p+start,lit);}
   o+=1u+lit;
  }
 }
 return o;
}
static __attribute__((minsize)) void bbp2_bitmap(const uint8_t*p,size_t n,uint8_t*out){size_t i,bits=(n+7u)/8u,v=bits;
 bbp2_clear(out,bits);
 for(i=0;i<n;i++)if(p[i]){out[i>>3u]|=(uint8_t)(1u<<(i&7u));out[v++]=p[i];}
}
static __attribute__((minsize)) int bbp2_inflate(const uint8_t *p,size_t encoded,uint8_t*out,size_t n,unsigned mode){
 size_t i=0,j=0,k;
 if(mode==0u){if(encoded!=n)return BBP2_INVALID;bbp2_copy(out,p,n);return BBP2_OK;}
 if(mode==1u){size_t bits=(n+7u)/8u;if(encoded<bits)return BBP2_INVALID;
  if(n%8u&& (p[bits-1u]>>(n%8u)))return BBP2_INVALID;
  for(k=0;k<n;k++){if((p[k>>3u]>>(k&7u))&1u){
    if(bits>=encoded||!p[bits])return BBP2_INVALID;out[k]=p[bits++];
   }else out[k]=0u;}
  return bits==encoded?BBP2_OK:BBP2_INVALID;
 }
 if(mode!=2u)return BBP2_UNSUPPORTED;
 while(i<encoded){unsigned ctl=p[i++];size_t amount;
  if(ctl<128u){amount=(size_t)ctl+1u;
   if(amount>encoded-i||amount>n-j)return BBP2_INVALID;
   bbp2_copy(out+j,p+i,amount);i+=amount;j+=amount;
  }else if(ctl<192u){amount=(size_t)(ctl&63u)+3u;
   if(i==encoded||amount>n-j)return BBP2_INVALID;
   for(k=0;k<amount;k++)out[j+k]=p[i];i++;j+=amount;
  }else{amount=(size_t)(ctl&63u)+1u;
   if(amount>n-j)return BBP2_INVALID;
   bbp2_clear(out+j,amount);j+=amount;}
 }
 return j==n?BBP2_OK:BBP2_INVALID;
}
static __attribute__((minsize)) uint32_t bbp2_crc_stream(uint32_t c,const uint8_t*p,size_t n){size_t i;unsigned j;
 for(i=0;i<n;i++){c^=p[i];for(j=0;j<8u;j++)c=(c>>1)^(0xedb88320u&(0u-(c&1u)));}return c;
}
static __attribute__((minsize)) void bbp2_choice(const uint8_t*p,size_t len,size_t*size,unsigned*method){
 size_t z=(len+7u)/8u+bbp2_count_nonzero(p,len),rl=bbp2_rle(p,len,0);
 *size=len;*method=0u;
 if(z<*size){*size=z;*method=1u;}
 if(rl<*size){*size=rl;*method=2u;}
}
__attribute__((minsize)) int bbp2_encode_sections(const bbp2_section*sec,size_t count,const uint8_t bank[32],
                          uint32_t generation,uint8_t*out,size_t cap,size_t*used){
 size_t i,j,raw=56u,packed=56u,pos=56u,sz;unsigned method;uint8_t legacy[56];uint32_t crc;
 if(used)*used=0u;
 if(!sec||!bank||!out||!used||count==0u||count>BBP2_MAX_SECTIONS)return BBP2_INVALID;
 /* Bounds, source disjointness and duplicate-tag checks before ANY output. */
 for(i=0;i<count;i++){
  if(!sec[i].tag||!sec[i].bytes||!sec[i].length||
     bbp2_overlap(sec[i].bytes,sec[i].length,out,cap))return BBP2_INVALID;
  for(j=0;j<i;j++)if(sec[j].tag==sec[i].tag)return BBP2_INVALID;
  if(raw+4u+(size_t)sec[i].length>BBP2_MAX_BBP1)return BBP2_INVALID;
  raw+=4u+(size_t)sec[i].length;
  bbp2_choice(sec[i].bytes,sec[i].length,&sz,&method);
  if(sz>65535u||packed+8u+sz>BBP2_MAX_RECORD)return BBP2_INVALID;
  packed+=8u+sz;
 }
 if(packed>=raw)return BBP2_NOT_SMALLER;
 if(cap<packed)return BBP2_SPACE;
 bbp2_clear(legacy,sizeof(legacy));bbp2_copy(legacy,(const uint8_t*)"BBP1",4u);
 bbp2_w16(legacy+4u,1u);bbp2_w16(legacy+6u,56u);bbp2_w32(legacy+8u,(uint32_t)raw);
 bbp2_w32(legacy+12u,generation);bbp2_copy(legacy+20u,bank,32u);
 bbp2_w16(legacy+52u,(uint16_t)count);
 crc=bbp2_crc_stream(~0u,legacy,sizeof(legacy));
 for(i=0;i<count;i++){
  uint8_t tlv[4];const uint8_t *p=sec[i].bytes;size_t len=sec[i].length;
  bbp2_w16(tlv,sec[i].tag);bbp2_w16(tlv+2u,(uint16_t)len);
  crc=bbp2_crc_stream(crc,tlv,sizeof(tlv));crc=bbp2_crc_stream(crc,p,len);
  bbp2_choice(p,len,&sz,&method);
  bbp2_w16(out+pos,sec[i].tag);bbp2_w16(out+pos+2u,(uint16_t)len);
  bbp2_w16(out+pos+4u,(uint16_t)sz);out[pos+6u]=(uint8_t)method;out[pos+7u]=0u;pos+=8u;
  if(method==0u)bbp2_copy(out+pos,p,sz);
  else if(method==1u)bbp2_bitmap(p,len,out+pos);
  else if(bbp2_rle(p,len,out+pos)!=sz)return BBP2_INVALID;
  pos+=sz;
 }
 bbp2_copy(out,(const uint8_t*)"BBP2",4u);bbp2_w16(out+4u,2u);bbp2_w16(out+6u,56u);
 bbp2_w32(out+8u,(uint32_t)raw);bbp2_w32(out+12u,generation);bbp2_w32(out+16u,~crc);
 bbp2_copy(out+20u,bank,32u);bbp2_w16(out+52u,(uint16_t)count);bbp2_w16(out+54u,0u);
 *used=pos;return BBP2_OK;
}
#ifndef BBP2_EMBEDDED_MINIMAL
__attribute__((minsize)) int bbp2_encode(const uint8_t*src,size_t n,uint8_t*out,size_t cap,size_t*used){
 size_t at=56u,pos=56u,i;uint16_t count;int rc;
 if(used)*used=0u;
 if(!out||!used||(rc=bbp2_verify_bbp1(src,n,0))!=BBP2_OK)return BBP2_INVALID;
 if(bbp2_overlap(src,n,out,cap))return BBP2_ALIAS;
 if(cap<56u)return BBP2_SPACE;
 count=bbp2_u16(src+52u);
 for(i=0;i<count;i++){
  uint16_t tag=bbp2_u16(src+at),length=bbp2_u16(src+at+2u);size_t z,rl,chosen;unsigned method=0u;
  const uint8_t *p=src+at+4u;at+=(size_t)length+4u;
  z=(size_t)((length+7u)/8u)+bbp2_count_nonzero(p,length);rl=bbp2_rle(p,length,0);
  chosen=length;if(z<chosen){chosen=z;method=1u;}if(rl<chosen){chosen=rl;method=2u;}
  if(chosen>65535u||cap-pos<8u||chosen>cap-pos-8u)return BBP2_SPACE;
  bbp2_w16(out+pos,tag);bbp2_w16(out+pos+2u,length);bbp2_w16(out+pos+4u,(uint16_t)chosen);
  out[pos+6u]=(uint8_t)method;out[pos+7u]=0u;pos+=8u;
  if(method==0u)bbp2_copy(out+pos,p,chosen);
  else if(method==1u)bbp2_bitmap(p,length,out+pos);
  else if(bbp2_rle(p,length,out+pos)!=chosen)return BBP2_INVALID;
  pos+=chosen;
 }
 bbp2_copy(out,(const uint8_t*)"BBP2",4u);bbp2_w16(out+4u,2u);bbp2_w16(out+6u,56u);
 bbp2_w32(out+8u,(uint32_t)n);bbp2_w32(out+12u,bbp2_u32(src+12u));bbp2_w32(out+16u,bbp2_u32(src+16u));
 bbp2_copy(out+20u,src+20u,32u);bbp2_w16(out+52u,count);bbp2_w16(out+54u,0u);
 *used=pos;return BBP2_OK;
}
__attribute__((minsize)) int bbp2_decode(const uint8_t*src,size_t n,uint8_t*out,size_t cap,size_t*used,const uint8_t bank[32]){
 size_t pos=56u,at=56u,i,j;uint16_t count,seen[BBP2_MAX_SECTIONS];int rc;
 if(used)*used=0u;
 if(!src||!out||!used||n<56u||n>BBP2_MAX_RECORD||!bbp2_equal(src,(const uint8_t*)"BBP2",4u)||
    bbp2_u16(src+4u)!=2u||bbp2_u16(src+6u)!=56u||bbp2_u16(src+54u)!=0u||
    bbp2_u32(src+8u)<56u||bbp2_u32(src+8u)>BBP2_MAX_BBP1)return BBP2_INVALID;
 if(bbp2_overlap(src,n,out,cap))return BBP2_ALIAS;
 if(bank&&!bbp2_equal(src+20u,bank,32u))return BBP2_BANK;
 if(cap<(size_t)bbp2_u32(src+8u))return BBP2_SPACE;
 count=bbp2_u16(src+52u);if(!count||count>BBP2_MAX_SECTIONS)return BBP2_INVALID;
 bbp2_copy(out,(const uint8_t*)"BBP1",4u);bbp2_w16(out+4u,1u);bbp2_w16(out+6u,56u);
 bbp2_w32(out+8u,bbp2_u32(src+8u));bbp2_w32(out+12u,bbp2_u32(src+12u));bbp2_w32(out+16u,bbp2_u32(src+16u));
 bbp2_copy(out+20u,src+20u,32u);bbp2_w16(out+52u,count);bbp2_w16(out+54u,0u);
 for(i=0;i<count;i++){
  uint16_t tag,raw,encoded;unsigned mode;
  if(n-pos<8u)return BBP2_INVALID;
  tag=bbp2_u16(src+pos);raw=bbp2_u16(src+pos+2u);encoded=bbp2_u16(src+pos+4u);mode=src[pos+6u];
  if(!tag||!raw||src[pos+7u]||encoded>n-pos-8u||
     at>(size_t)bbp2_u32(src+8u)||((size_t)bbp2_u32(src+8u)-at)<4u||
     raw>(size_t)bbp2_u32(src+8u)-at-4u)return BBP2_INVALID;
  for(j=0;j<i;j++)if(tag==seen[j])return BBP2_INVALID;
  seen[i]=tag;
  bbp2_w16(out+at,tag);bbp2_w16(out+at+2u,raw);at+=4u;
  rc=bbp2_inflate(src+pos+8u,encoded,out+at,raw,mode);if(rc!=BBP2_OK)return rc;
  at+=raw;pos+=(size_t)encoded+8u;
 }
 if(pos!=n||at!=bbp2_u32(src+8u))return BBP2_INVALID;
 rc=bbp2_verify_bbp1(out,at,bank);if(rc!=BBP2_OK)return rc;
 *used=at;return BBP2_OK;
}
__attribute__((minsize)) int bbp2_best(const uint8_t*src,size_t n,uint8_t*out,size_t cap,size_t*used){
 size_t z=0;int rc;
 if(used)*used=0u;
 if(!used||!out||!src)return BBP2_INVALID;
 if(bbp2_overlap(src,n,out,cap))return BBP2_ALIAS;
 if(bbp2_verify_bbp1(src,n,0)!=BBP2_OK)return BBP2_INVALID;
 rc=bbp2_encode(src,n,out,cap,&z);
 if(rc==BBP2_OK && z<n){*used=z;return BBP2_OK;}
 if(cap<n)return BBP2_SPACE;
 bbp2_copy(out,src,n);*used=n;return BBP2_OK;
}
__attribute__((minsize)) int bbp2_restore(const uint8_t*src,size_t n,uint8_t*out,size_t cap,size_t*used,const uint8_t bank[32]){
 if(used)*used=0u;
 if(!src||!out||!used||n<4u)return BBP2_INVALID;
 if(bbp2_overlap(src,n,out,cap))return BBP2_ALIAS;
 if(bbp2_equal(src,(const uint8_t*)"BBP2",4u))return bbp2_decode(src,n,out,cap,used,bank);
 if(bbp2_verify_bbp1(src,n,bank)!=BBP2_OK)return bbp2_verify_bbp1(src,n,bank);
 if(cap<n)return BBP2_SPACE;
 bbp2_copy(out,src,n);*used=n;return BBP2_OK;
}

#endif /* BBP2_EMBEDDED_MINIMAL */

/* Stage S: transactional (relative to LIVE MUSICAL STATE) decode into the
 * existing Stage D static pack buffers. No full-size second BBP1 buffer.
 * Re-create the canonical BBP1 CRC as a byte stream while decoding each TLV.
 * A caller may only re-encode a normal BBP1 from these scratch arrays after
 * this returns BBP2_OK, verifying the result matches the stored header CRC.
 */
__attribute__((minsize)) int bbp2_decode_to_sections(const uint8_t *src,size_t n,bbp2_sink *sinks,
                            size_t count,const uint8_t bank[32],
                            size_t *legacy_size,uint32_t *generation){
 size_t pos=56u,raw_at=56u,i,j;uint32_t crc;uint8_t legacy[56];
 if(legacy_size)*legacy_size=0u;
 if(generation)*generation=0u;
 if(!src||!sinks||!bank||!legacy_size||!generation||
    !count||count>BBP2_MAX_SECTIONS)return BBP2_INVALID;
 for(i=0;i<count;i++)sinks[i].length=0u;
 for(i=0;i<count;i++){
  if(!sinks[i].bytes||!sinks[i].tag||!sinks[i].capacity||
     bbp2_overlap(src,n,sinks[i].bytes,sinks[i].capacity))return BBP2_ALIAS;
  for(j=0;j<i;j++){
   if(sinks[i].tag==sinks[j].tag||bbp2_overlap(sinks[i].bytes,sinks[i].capacity,
     sinks[j].bytes,sinks[j].capacity))return BBP2_ALIAS;
  }
 }
 if(n<56u||n>BBP2_MAX_RECORD||!bbp2_equal(src,(const uint8_t*)"BBP2",4u)||
    bbp2_u16(src+4u)!=2u||bbp2_u16(src+6u)!=56u||bbp2_u16(src+54u)!=0u||
    bbp2_u16(src+52u)!=count||bbp2_u32(src+8u)<56u||
    bbp2_u32(src+8u)>BBP2_MAX_BBP1)return BBP2_INVALID;
 if(!bbp2_equal(src+20u,bank,32u))return BBP2_BANK;
 bbp2_clear(legacy,sizeof(legacy));bbp2_copy(legacy,(const uint8_t*)"BBP1",4u);
 bbp2_w16(legacy+4u,1u);bbp2_w16(legacy+6u,56u);bbp2_w32(legacy+8u,bbp2_u32(src+8u));
 bbp2_w32(legacy+12u,bbp2_u32(src+12u));bbp2_copy(legacy+20u,bank,32u);
 bbp2_w16(legacy+52u,(uint16_t)count);
 crc=bbp2_crc_stream(~0u,legacy,sizeof(legacy));
 for(i=0;i<count;i++){
  uint16_t tag,decoded,encoded;uint8_t tlv[4];unsigned method;int rc;
  if(pos>n||n-pos<8u)return BBP2_INVALID;
  tag=bbp2_u16(src+pos);decoded=bbp2_u16(src+pos+2u);
  encoded=bbp2_u16(src+pos+4u);method=src[pos+6u];
  if(!tag||tag!=sinks[i].tag||!decoded||src[pos+7u]!=0u||
     (size_t)encoded>n-pos-8u||decoded>sinks[i].capacity||
     raw_at>(size_t)bbp2_u32(src+8u)||
     (size_t)bbp2_u32(src+8u)-raw_at<4u||
     (size_t)decoded>(size_t)bbp2_u32(src+8u)-raw_at-4u)return BBP2_INVALID;
  bbp2_w16(tlv,tag);bbp2_w16(tlv+2u,decoded);
  crc=bbp2_crc_stream(crc,tlv,sizeof(tlv));
  rc=bbp2_inflate(src+pos+8u,encoded,sinks[i].bytes,decoded,method);
  if(rc!=BBP2_OK)return rc;
  crc=bbp2_crc_stream(crc,sinks[i].bytes,decoded);
  raw_at+=4u+(size_t)decoded;pos+=8u+(size_t)encoded;
 }
 if(pos!=n||raw_at!=(size_t)bbp2_u32(src+8u)||~crc!=bbp2_u32(src+16u))
  return BBP2_INVALID;
 /* Only successful full-record authentication authorises scratch lengths. */
 pos=56u;
 for(i=0;i<count;i++){
  sinks[i].length=bbp2_u16(src+pos+2u);
  pos+=8u+(size_t)bbp2_u16(src+pos+4u);
 }
 *legacy_size=raw_at;*generation=bbp2_u32(src+12u);
 return BBP2_OK;
}

/* After authenticating the complete BBP2 stream, rebuild ordinary BBP1 in
 * its ORIGINAL record buffer using the firmware's existing bb71_encode.
 * This intentionally cannot bbp2_run while its scratch aliases record storage.
 */
__attribute__((minsize)) int bbp2_rehydrate_inplace(uint8_t *record,size_t stored_size,size_t capacity,
                            bbp2_sink *sinks,size_t count,
                            const uint8_t bank[32],bbp2_legacy_encoder encoder,
                            size_t *recovered_size){
 bbp2_section sec[BBP2_MAX_SECTIONS];size_t expected,actual=0u,i;
 uint32_t generation,expected_crc;int rc;
 if(recovered_size)*recovered_size=0u;
 if(!record||!bank||!recovered_size||!encoder||
    stored_size<56u||stored_size>capacity||!sinks||
    count==0u||count>BBP2_MAX_SECTIONS)return BBP2_INVALID;
 if(bbp2_equal(record,(const uint8_t*)"BBP1",4u)){
  rc=bbp2_verify_bbp1(record,stored_size,bank);
  if(rc==BBP2_OK)*recovered_size=stored_size;
  return rc;
 }
 if(!bbp2_equal(record,(const uint8_t*)"BBP2",4u))return BBP2_INVALID;
 expected_crc=bbp2_u32(record+16u);
 rc=bbp2_decode_to_sections(record,stored_size,sinks,count,bank,
                            &expected,&generation);
 if(rc!=BBP2_OK)return rc;
 for(i=0u;i<count;i++){
  sec[i].tag=sinks[i].tag;
  sec[i].bytes=sinks[i].bytes;
  sec[i].length=sinks[i].length;
 }
 if(capacity<expected)return BBP2_SPACE;
 /* One pointer becomes reusable only after every section is in scratch. */
 if(encoder(record,capacity,bank,generation,sec,count,&actual)!=0 ||
    actual!=expected || bbp2_verify_bbp1(record,actual,bank)!=BBP2_OK ||
    bbp2_u32(record+16u)!=expected_crc)return BBP2_INVALID;
 *recovered_size=actual;
 return BBP2_OK;
}
