/* SPDX-License-Identifier: GPL-3.0-only
 * BK11B: read-only, allocation-free parser for BK11 host-only fixture.
 * Not linked into FM808. Flash region ownership NOT established.
 */
#include "bk11b_bank.h"

static uint32_t bk11b_le32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1]<<8) |
           ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}
static uint32_t bk11b_crc32_bytes(const uint8_t *p, size_t n)
{
    uint32_t c = ~0u;
    size_t i; unsigned j;
    for (i=0;i<n;i++) {
        c ^= p[i];
        for (j=0;j<8;j++) c = (c>>1) ^ (0xEDB88320u & (0u-(c&1u)));
    }
    return ~c;
}
static uint32_t bk11b_rr(uint32_t x,unsigned n){return (x>>n)|(x<<(32u-n));}
static const uint32_t bk11b_k256[64]={
  0x428a2f98u,0x71374491u,0xb5c0fbcfu,0xe9b5dba5u,0x3956c25bu,0x59f111f1u,0x923f82a4u,0xab1c5ed5u,
  0xd807aa98u,0x12835b01u,0x243185beu,0x550c7dc3u,0x72be5d74u,0x80deb1feu,0x9bdc06a7u,0xc19bf174u,
  0xe49b69c1u,0xefbe4786u,0x0fc19dc6u,0x240ca1ccu,0x2de92c6fu,0x4a7484aau,0x5cb0a9dcu,0x76f988dau,
  0x983e5152u,0xa831c66du,0xb00327c8u,0xbf597fc7u,0xc6e00bf3u,0xd5a79147u,0x06ca6351u,0x14292967u,
  0x27b70a85u,0x2e1b2138u,0x4d2c6dfcu,0x53380d13u,0x650a7354u,0x766a0abbu,0x81c2c92eu,0x92722c85u,
  0xa2bfe8a1u,0xa81a664bu,0xc24b8b70u,0xc76c51a3u,0xd192e819u,0xd6990624u,0xf40e3585u,0x106aa070u,
  0x19a4c116u,0x1e376c08u,0x2748774cu,0x34b0bcb5u,0x391c0cb3u,0x4ed8aa4au,0x5b9cca4fu,0x682e6ff3u,
  0x748f82eeu,0x78a5636fu,0x84c87814u,0x8cc70208u,0x90befffau,0xa4506cebu,0xbef9a3f7u,0xc67178f2u};
static void bk11b_sha256_block(uint32_t h[8],const uint8_t *p)
{
    uint32_t w[64],a,b,c,d,e,f,g,x,t1,t2;unsigned i;
    for(i=0;i<16;i++)w[i]=((uint32_t)p[4u*i]<<24)|((uint32_t)p[4u*i+1u]<<16)|
                              ((uint32_t)p[4u*i+2u]<<8)|p[4u*i+3u];
    for(i=16;i<64;i++){
        uint32_t z=w[i-15],y=w[i-2];
        w[i]=(bk11b_rr(y,17)^bk11b_rr(y,19)^(y>>10))+w[i-7]+(bk11b_rr(z,7)^bk11b_rr(z,18)^(z>>3))+w[i-16];
    }
    a=h[0];b=h[1];c=h[2];d=h[3];e=h[4];f=h[5];g=h[6];x=h[7];
    for(i=0;i<64;i++){
        t1=x+(bk11b_rr(e,6)^bk11b_rr(e,11)^bk11b_rr(e,25))+((e&f)^((~e)&g))+bk11b_k256[i]+w[i];
        t2=(bk11b_rr(a,2)^bk11b_rr(a,13)^bk11b_rr(a,22))+((a&b)^(a&c)^(b&c));
        x=g;g=f;f=e;e=d+t1;d=c;c=b;b=a;a=t1+t2;
    }
    h[0]+=a;h[1]+=b;h[2]+=c;h[3]+=d;h[4]+=e;h[5]+=f;h[6]+=g;h[7]+=x;
}
static void bk11b_sha256_bytes(const uint8_t *p,size_t n,uint8_t out[32])
{
    uint32_t h[8]={0x6a09e667u,0xbb67ae85u,0x3c6ef372u,0xa54ff53au,
                   0x510e527fu,0x9b05688cu,0x1f83d9abu,0x5be0cd19u};
    uint8_t tail[128]={0};uint64_t bit_count=(uint64_t)n*8u;
    size_t rem,off=0,i;
    while(n-off>=64u){bk11b_sha256_block(h,p+off);off+=64u;}
    rem=n-off;
    for(i=0;i<rem;i++)tail[i]=p[off+i];
    tail[rem]=0x80u;
    if(rem>=56u){bk11b_sha256_block(h,tail);for(i=0;i<64u;i++)tail[i]=0u;}
    for(i=0;i<8u;i++)tail[56u+i]=(uint8_t)(bit_count>>(56u-8u*i));
    bk11b_sha256_block(h,tail);
    for(i=0;i<8u;i++){
        out[4u*i]=(uint8_t)(h[i]>>24);
        out[4u*i+1u]=(uint8_t)(h[i]>>16);
        out[4u*i+2u]=(uint8_t)(h[i]>>8);
        out[4u*i+3u]=(uint8_t)h[i];
    }
}
int bk11b_bank_validate(const uint8_t *image,size_t n,bk11b_bank *bank)
{
    uint8_t digest[32],seen[BK11B_VOICES]={0};unsigned i,used=0;
    const uint8_t *map,*packed;
    if(bank){bank->valid=0u;bank->image=0;bank->id_map=0;bank->voices=0;}
    if(!bank||!image||n!=BK11B_IMAGE_BYTES)return -1;
    if(image[0]!='B'||image[1]!='K'||image[2]!='1'||image[3]!='1')return -1;
    if(bk11b_le32(image+4)!=1u||bk11b_le32(image+8)!=BK11B_VOICES||
       bk11b_le32(image+12)!=BK11B_PRESETS||bk11b_le32(image+16)!=BK11B_VOICES*BK11B_VOICE_BYTES)return -1;
    if(bk11b_crc32_bytes(image,60)!=bk11b_le32(image+60))return -1;
    map=image+64u;packed=image+192u;
    if(bk11b_crc32_bytes(map,128u)!=bk11b_le32(image+20)||
       bk11b_crc32_bytes(packed,6400u)!=bk11b_le32(image+24))return -1;
    bk11b_sha256_bytes(map,128u+6400u,digest);
    for(i=0;i<32u;i++)if(digest[i]!=image[28u+i])return -1;
    for(i=6592u;i<BK11B_IMAGE_BYTES;i++)if(image[i]!=255u)return -1;
    for(i=0;i<BK11B_PRESETS;i++){
        unsigned slot=map[i];
        if(slot==255u)continue;
        if(slot>=BK11B_VOICES||seen[slot])return -1;
        seen[slot]=1u;used++;
    }
    if(used!=BK11B_VOICES)return -1;
    bank->image=image;bank->id_map=map;bank->voices=packed;bank->valid=1u;
    return 0;
}
int bk11b_bank_decode(const bk11b_bank *bank,unsigned id,uint8_t out[BK11B_VCED_BYTES])
{
    const uint8_t *b;unsigned op,i,p,u,slot;
    if(!bank||!bank->valid||!bank->id_map||!bank->voices||!out||
       id<1u||id>BK11B_PRESETS)return -1;
    slot=bank->id_map[id-1u];
    if(slot>=BK11B_VOICES)return -1;
    b=bank->voices+slot*BK11B_VOICE_BYTES;
    for(op=0u;op<6u;op++){
        p=op*17u;u=op*21u;
        for(i=0u;i<11u;i++)out[u+i]=b[p+i];
        out[u+11u]=b[p+11u]&3u;out[u+12u]=(b[p+11u]>>2u)&3u;
        out[u+13u]=b[p+12u]&7u;out[u+14u]=b[p+13u]&3u;
        out[u+15u]=(b[p+13u]>>2u)&7u;out[u+16u]=b[p+14u];
        out[u+17u]=b[p+15u]&1u;out[u+18u]=(b[p+15u]>>1u)&31u;
        out[u+19u]=b[p+16u];out[u+20u]=(b[p+12u]>>3u)&15u;
    }
    for(i=0u;i<9u;i++)out[126u+i]=b[102u+i];
    out[135u]=b[111u]&7u;out[136u]=(b[111u]>>3u)&1u;
    for(i=0u;i<4u;i++)out[137u+i]=b[112u+i];
    out[141u]=b[116u]&1u;out[142u]=(b[116u]>>1u)&7u;
    out[143u]=(b[116u]>>4u)&7u;out[144u]=b[117u];
    for(i=0u;i<10u;i++)out[145u+i]=b[118u+i];
    return 0;
}
