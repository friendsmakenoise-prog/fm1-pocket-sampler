/* Host test harness: bridges BBX1 packets from Python producer into
   the EXACT firmware C core. No hardware / flash imports. */
#include <stdint.h>
#include <stdio.h>
#include "../../hardware/ac791n/project/bbx_receipt_core.c"
int main(void){
 bbx_receipt_state s={0}; uint8_t frame[256],hdr[7];
 for(;;){
  uint32_t n,ms;bbx_receipt_ack a;int r;
  if(!fread(hdr,1,7,stdin))return 0;
  n=(uint32_t)hdr[0]|(uint32_t)hdr[1]<<8u;
  ms=(uint32_t)hdr[2]|(uint32_t)hdr[3]<<8u|(uint32_t)hdr[4]<<16u|(uint32_t)hdr[5]<<24u;
  if(n>sizeof frame||fread(frame,1,n,stdin)!=n)return 2;
  r=bbx_receipt_receive(&s,frame,n,ms,hdr[6],&a);
  if(printf("%d,%u,%u,%u,%u,%u,%u,%u,%u\n",r,a.op,a.nonce,a.slot,a.index,a.status,
            a.bytes,s.active,s.verified)<0)return 3;
 }
}
