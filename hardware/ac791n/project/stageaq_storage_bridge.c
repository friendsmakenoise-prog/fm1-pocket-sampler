/* Stage AQ / FM-1_795: BBX1 firmware integration, explicit WRITE LOCK.
 * GPL-3.0-only. Installed as a source include AFTER OTA frame and wire functions.
 * For this review build no destructive NOR instruction may be invoked.
 * The real SFC encoder / RAM program adapter is present for linker assessment;
 * the authorisation latch is deliberately and permanently zero here.
 */
#include "bba_slot.h"
#include "bba_bbx1.h"

#define STAGEAQ_WRITE_GATE 0u
#if STAGEAQ_WRITE_GATE != 0
#error "Stage AQ review candidate must never enable hardware NOR writes"
#endif
#if BBA_SLOT_A != 0x80000u || BBA_SLOT_END != 0x93000u || BBA_HEADER != 1024u
#error "Stage AQ unexpected partition geometry"
#endif

static bba_flash stageaq_storage;
static bba_bbx1 stageaq_transfer;
static const char stageaq_marker[] __attribute__((used))="BBX1-A-SLOT-AQ-795-WRITE-LOCKED";

/* Mirrors the *packaged* AC791N 32-byte SFC key stream. A raw NOR write must
 * be encoded for its physical address before an ordinary CPU XIP load can
 * recover the intended data. Do not use the raw ota_fread output as PCM. */
static __attribute__((used,noinline)) void stageaq_encode_sfc(uint32_t off,
 const uint8_t *source,uint8_t *output,uint32_t n)
{
 uint32_t i, j, block, at;uint16_t state;
 for(i=0u;i<n;){
  at=off+i;block=at&~31u;
  state=(uint16_t)(0x980fu^((block-0x4000u)>>2));
  for(j=0u;j<(at-block);j++)state=(uint16_t)((state<<1u)^((state&0x8000u)?0x1021u:0u));
  do{
   output[i]=source[i]^(uint8_t)state;
   state=(uint16_t)((state<<1u)^((state&0x8000u)?0x1021u:0u));
   i++;
  }while(i<n && ((off+i)&31u)!=0u);
 }
}

/* Only serial-flash controller operations that explicitly bound ALL effects
 * to 0x80000..0x92FFF. These are not reachable in this locked candidate. */
static RAMFN __attribute__((used)) int stageaq_erase4k_ram(uint32_t off,uint32_t*took)
{
 fl_saved_t saved;int rc;
 if((off&4095u)||!FL_IN(off,4096u,BBA_SLOT_A,BBA_SLOT_END))return -1;
 if(fl_enter(&saved))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else{
  fl_cs(0);fl_tx(0x20);fl_addr(off);fl_cs(1);
  fl_inval(off,4096u);rc=fl_wait_ready(500000u,took);
 }
 fl_exit(&saved);return rc;
}
static RAMFN __attribute__((used)) int stageaq_program_ram(uint32_t off,
 const uint8_t *src,uint32_t n,uint32_t*took)
{
 fl_saved_t saved;int rc;uint32_t i;
 if(!src||!n||n>256u||((off&255u)+n)>256u||
    !FL_IN(off,n,BBA_SLOT_A,BBA_SLOT_END))return -1;
 if(fl_enter(&saved))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else{
  fl_cs(0);fl_tx(0x02);fl_addr(off);
  for(i=0;i<n;i++)fl_tx(src[i]);
  fl_cs(1);fl_inval(off,n);rc=fl_wait_ready(10000u,took);
 }
 fl_exit(&saved);return rc;
}

static int stageaq_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n)
{
 (void)ctx;
 return stageao_xip_read(0,off,dst,n);
}
static int stageaq_erase(void*ctx,uint32_t off)
{
 uint32_t irq,took=0;int rc;(void)ctx;
 if(!STAGEAQ_WRITE_GATE||!flash_ok||!bb40_audio_idle()||
    (off&4095u)||!FL_IN(off,4096u,BBA_SLOT_A,BBA_SLOT_END))return -1;
 irq=irq_save();rc=FL_FAR(stageaq_erase4k_ram)(off,&took);irq_restore(irq);
 fm1_wdt_feed();return rc;
}
static int stageaq_program(void*ctx,uint32_t off,const uint8_t*data,uint32_t n)
{
 uint32_t irq,took=0;int rc;uint8_t encoded[256];(void)ctx;
 if(!STAGEAQ_WRITE_GATE||!flash_ok||!bb40_audio_idle()||!data||
    !n||n>256u||((off&255u)+n)>256u||
    !FL_IN(off,n,BBA_SLOT_A,BBA_SLOT_END))return -1;
 stageaq_encode_sfc(off,data,encoded,n);
 irq=irq_save();rc=FL_FAR(stageaq_program_ram)(off,encoded,n,&took);
 irq_restore(irq);fm1_wdt_feed();return rc;
}
static void stageaq_set_permissions(void)
{
 stageaq_storage.ctx=0;
 stageaq_storage.read=stageaq_read;
 stageaq_storage.erase4k=stageaq_erase;
 stageaq_storage.program=stageaq_program;
 stageaq_storage.owned_by_bboy=1u; /* packaged slot only, not blanket flash authority */
 stageaq_storage.write_authorised=0u; /* must remain zero in Stage AQ */
}

/* Existing BBX1 body framing and ACK layout from Stage AD/AC, now passed to
 * Stage AM receiver rather than a second receipt-only state machine.
 * Device has no independent proof of a Companion backup or blank project yet:
 * both authorisation inputs remain FALSE until production policy is wired. */
static __attribute__((used,noinline)) uint32_t bbx_receipt_service(void)
{
 const uint8_t *p;uint32_t n,i,sum=0u; bba_reply a;
 uint8_t wire[15];int idle;
 if(!ota_frame_get(&p,&n))return 0u;
 if(n<4u||p[0]!=0x7Du||p[1]!=0x42u||p[2]!=0x42u||p[3]!=0x02u)return 0u;
 idle=!bb430_seq_running&&!bb40_preview.active&&!fm1_in.notes&&bb40_audio_idle();
 stageaq_set_permissions();
 (void)bba_bbx1_receive(&stageaq_transfer,&stageaq_storage,p,n,
     bb_ms(),idle,0,0,&a);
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
