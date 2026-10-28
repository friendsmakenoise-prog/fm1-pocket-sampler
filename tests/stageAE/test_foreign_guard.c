#include "../../hardware/ac791n/project/bbx_sample_a_shadow.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static uint8_t flash[BBX_A_HI-BBX_A_LO],src[BBX_A_SAMPLE_BYTES];
static unsigned erases,programs;
static int bound(uint32_t off,uint32_t n){return off>=BBX_A_LO&&off<=BBX_A_HI&&n<=BBX_A_HI-off;}
static int readf(void*x,uint32_t off,uint8_t*b,uint32_t n){(void)x;if(!bound(off,n))return -1;memcpy(b,flash+off-BBX_A_LO,n);return 0;}
static int erasef(void*x,uint32_t off){(void)x;if(!bound(off,4096)||off%4096)return -1;erases++;memset(flash+off-BBX_A_LO,255,4096);return 0;}
static int writef(void*x,uint32_t off,const uint8_t*b,uint32_t n){uint32_t i;(void)x;if(!bound(off,n)||n>256||!n||(off%256)+n>256)return -1;programs++;
 for(i=0;i<n;i++){uint8_t*d=flash+off-BBX_A_LO+i;if((*d&b[i])!=b[i])return -1;*d&=b[i];}return 0;}
static const bbx_a_io io={0,readf,erasef,writef};
static int saveit(void){bbx_a_txn t;uint32_t i;int r=bbx_a_begin(&t,&io,bbx_a_crc32(0,src,BBX_A_SAMPLE_BYTES));if(r)return r;
 for(i=0;i<BBX_A_SAMPLE_BYTES;i+=32){r=bbx_a_feed(&t,i,src+i,32);if(r)return r;}return bbx_a_finish(&t);}
static void reset(void){uint32_t i;memset(flash,255,sizeof flash);erases=programs=0;for(i=0;i<sizeof src;i++)src[i]=(uint8_t)(i*31u+i/13u);}
int main(void){bbx_a_saved a;uint8_t code=0;
 reset();
 /* Single foreign byte in an apparently erased slot: NEVER erase anything. */
 flash[BBX_A_SLOT_BYTES-1u]=0x00u;
 assert(bbx_a_scan(&io,&a)==BBX_A_NONE);
 assert(saveit()==BBX_A_FOREIGN);assert(erases==0u&&programs==0u);
 reset();
 /* Header erased, foreign byte deep in the SECOND slot: first save permitted,
  * but second save MUST reject the foreign data with zero additional erases. */
 flash[BBX_A_SLOT_BYTES+BBX_A_PAYLOAD_OFF+50000u]=0x42;
 assert(saveit()==BBX_A_OK);unsigned before=erases;
 assert(bbx_a_scan(&io,&a)==BBX_A_OK&&a.base==BBX_A_LO);
 assert(bbx_a_read_byte(&io,&a,21000u,&code)==BBX_A_OK&&code==src[21000u]);
 assert(saveit()==BBX_A_FOREIGN);assert(erases==before);
 reset();
 assert(saveit()==BBX_A_OK);
 /* Simulate a torn transfer to inactive slot, without a valid final header. */
 {bbx_a_txn t;assert(bbx_a_begin(&t,&io,0x1234)==BBX_A_OK);
  assert(bbx_a_feed(&t,0,src,32)==BBX_A_OK);bbx_a_abort(&t);}
 before=erases;assert(saveit()==BBX_A_FOREIGN);assert(erases==before);
 assert(bbx_a_scan(&io,&a)==BBX_A_OK&&a.base==BBX_A_LO);
 /* External audio corruption in committed copy: no false 'empty' rewrite. */
 reset();assert(saveit()==BBX_A_OK);
 flash[BBX_A_PAYLOAD_OFF+999u]^=1u;
 assert(bbx_a_scan(&io,&a)==BBX_A_NONE);before=erases;
 assert(saveit()==BBX_A_FOREIGN);assert(erases==before);
 /* Only a previously authenticated committed inactive slot can be overwritten. */
 reset();assert(saveit()==BBX_A_OK);assert(saveit()==BBX_A_OK);
 assert(saveit()==BBX_A_OK);
 assert(bbx_a_scan(&io,&a)==BBX_A_OK);
 assert(bbx_a_read_byte(&io,&a,BBX_A_SAMPLE_BYTES,&code)==BBX_A_INPUT);
 printf("PASS Stage AE: foreign bytes, torn writes, invalid CRC, slot selection, bounds and ROM fallback contract\n");return 0;
}
