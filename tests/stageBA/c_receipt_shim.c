#include "stageaz_bbx_receipt_core.h"
#include <stdint.h>
#include <stddef.h>
#include <string.h>
static bbx_receipt_state state;
void reset_device(void){memset(&state,0,sizeof(state));}
int receive_bytes(const uint8_t *p, uint32_t n, int idle, uint8_t reply[13]){
 bbx_receipt_ack a={0};uint32_t i,sum=0u;int rc;
 rc=bbx_receipt_receive(&state,p,n,1u,idle,&a);
 if(!rc)return 0;
 reply[0]=0x7du;reply[1]=0x42u;reply[2]=0x42u;reply[3]=0x02u;
 reply[4]=0x60u;reply[5]=a.op;reply[6]=a.nonce&127u;
 reply[7]=(a.nonce>>7u)&127u;reply[8]=a.slot;
 reply[9]=a.index&127u;reply[10]=(a.index>>7u)&127u;
 reply[11]=a.status;
 for(i=0;i<12;i++)sum+=reply[i];
 reply[12]=(127u-(sum&127u))&127u;
 return 1;
}
