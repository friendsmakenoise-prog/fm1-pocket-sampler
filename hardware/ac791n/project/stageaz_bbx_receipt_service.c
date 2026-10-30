/* SPDX-License-Identifier: GPL-3.0-only
 * Stage AZ / FM-1_803. REAL USB-MIDI receive, ABC verification, NO sample writes.
 * The original USB and OTA stacks are untouched.
 * Code included after ota_frame_get/ota_wire_send definitions.
 */
#include "stageaz_bbx_receipt_core.c"
static bbx_receipt_state bbx_ac_rx;
static const char BBX_STAGEAC_MARKER[] __attribute__((used)) =
    "STAGEAZ803-ABC-REHEARSAL";
static __attribute__((noinline,used)) uint32_t bbx_receipt_service(void)
{
 const uint8_t *p;uint32_t n,i,sum=0u;bbx_receipt_ack a;
 uint8_t wire[15];
 if(!ota_frame_get(&p,&n))return 0u;
 if(n<4u||p[0]!=0x7Du||p[1]!=0x42u||p[2]!=0x42u||p[3]!=0x02u)return 0u;
 /* Three-slot rehearsal must stop transport and avoid active notes/preview, with no NOR access. */
 (void)bbx_receipt_receive(&bbx_ac_rx,p,n,bb_ms(),
    !bb430_seq_running&&!bb40_preview.active&&!fm1_in.notes&&bb40_audio_idle(),&a);
 ota_frame_done();
 wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;wire[4]=0x02u;
 wire[5]=0x60u;wire[6]=a.op;wire[7]=(uint8_t)(a.nonce&0x7Fu);
 wire[8]=(uint8_t)(a.nonce>>7u);wire[9]=a.slot;
 wire[10]=(uint8_t)(a.index&0x7Fu);wire[11]=(uint8_t)(a.index>>7u);
 wire[12]=a.status;
 for(i=1u;i<13u;i++)sum+=wire[i];
 wire[13]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);wire[14]=0xF7u;
 (void)ota_wire_send(wire,sizeof wire);
 return 1u;
}
