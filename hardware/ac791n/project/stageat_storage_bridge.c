/* Stage AT / FM-1_796: BBX1 firmware integration, explicit WRITE LOCK.
 * GPL-3.0-only. Installed as a source include AFTER OTA frame and wire functions.
 * For this review build no destructive NOR instruction may be invoked.
 * The real SFC encoder / RAM program adapter is present for linker assessment;
 * the authorisation latch is deliberately and permanently zero here.
 */
#include "bba_slot.h"
#include "bba_bbx1.h"

#define STAGEAT_WRITE_GATE 0u
#if STAGEAT_WRITE_GATE != 0
#error "Stage AT review candidate must never enable hardware NOR writes"
#endif
#if BBA_SLOT_A != 0x80000u || BBA_SLOT_END != 0x93000u || BBA_HEADER != 1024u
#error "Stage AT unexpected partition geometry"
#endif

static bba_flash stageat_storage;
static bba_bbx1 stageat_transfer;
static const char stageat_marker[] __attribute__((used))="BBX1-ABC-CAP-AT-797-WRITE-LOCKED";

/* Mirrors the *packaged* AC791N 32-byte SFC key stream. A raw NOR write must
 * be encoded for its physical address before an ordinary CPU XIP load can
 * recover the intended data. Do not use the raw ota_fread output as PCM. */
static __attribute__((used,noinline)) void stageat_encode_sfc(uint32_t off,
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
static RAMFN __attribute__((used)) int stageat_erase4k_ram(uint32_t off,uint32_t*took)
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
static RAMFN __attribute__((used)) int stageat_program_ram(uint32_t off,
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

static int stageat_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n)
{
 (void)ctx;
 return stageao_xip_read(0,off,dst,n);
}
static int stageat_erase(void*ctx,uint32_t off)
{
 uint32_t irq,took=0;int rc;(void)ctx;
 if(!STAGEAT_WRITE_GATE||!flash_ok||!bb40_audio_idle()||
    (off&4095u)||!FL_IN(off,4096u,BBA_SLOT_A,BBA_SLOT_END))return -1;
 irq=irq_save();rc=FL_FAR(stageat_erase4k_ram)(off,&took);irq_restore(irq);
 fm1_wdt_feed();return rc;
}
static int stageat_program(void*ctx,uint32_t off,const uint8_t*data,uint32_t n)
{
 uint32_t irq,took=0;int rc;uint8_t encoded[256];(void)ctx;
 if(!STAGEAT_WRITE_GATE||!flash_ok||!bb40_audio_idle()||!data||
    !n||n>256u||((off&255u)+n)>256u||
    !FL_IN(off,n,BBA_SLOT_A,BBA_SLOT_END))return -1;
 stageat_encode_sfc(off,data,encoded,n);
 irq=irq_save();rc=FL_FAR(stageat_program_ram)(off,encoded,n,&took);
 irq_restore(irq);fm1_wdt_feed();return rc;
}
static void stageat_set_permissions(void)
{
 stageat_storage.ctx=0;
 stageat_storage.read=stageat_read;
 stageat_storage.erase4k=stageat_erase;
 stageat_storage.program=stageat_program;
 stageat_storage.owned_by_bboy=1u; /* packaged slot only, not blanket flash authority */
 stageat_storage.write_authorised=0u; /* must remain zero in Stage AT */
}

/* Stage AT: the established BBX1 A transport still owns 0x10..0x15.
 * Read-only 0x16 STATUS is an additive diagnostic, never a capability to write.
 * Reply keeps the existing 15-byte BBX1 ACK format: index bit0 = Sample A
 * boot CRC valid; status = VERIFIED/CRC. No firmware or sample write occurs.
 * The legacy Stage AD Crate is not changed to send 0x16 in this release.
 */
static int stageat_status_request(const uint8_t *p,uint32_t n,bba_reply *a)
{
 uint32_t i,sum=0u;
 if(!p||!a||n!=12u||p[4]!=0x16u||p[7]!=0u||p[8]!=0u||p[9]!=0u||p[10]!=0u)return 0;
 for(i=0u;i<n;i++){if(p[i]>127u)return 0;sum+=p[i];}
 if((sum&127u)!=127u)return 0;
 a->op=0x16u;a->slot=0u;a->nonce=(uint16_t)(p[5]|((uint16_t)p[6]<<7u));
 a->index=bba_a_valid?1u:0u;
 a->status=bba_a_valid?BBA_R_VERIFIED:BBA_R_CRC;
 return 1;
}

/* Stage AT op 0x17 CAPABILITY: read-only and never declares writable storage.
 * Reply index mask: bit0=A runtime CRC good, bit1=B built into app,
 * bit2=C built into app. B/C bits are packaging claims, NOT runtime CRCs.
 * Reply status is ALWAYS LOCKED, even when A/B/C are present; this prevents
 * desktop code confusing a successful diagnostic with permission to upload.
 */
static int stageat_capability_request(const uint8_t *p,uint32_t n,bba_reply *a)
{
 uint32_t i,sum=0u;
 if(!p||!a||n!=12u||p[4]!=0x17u||p[7]!=0u||p[8]!=0u||
    p[9]!=0u||p[10]!=0u)return 0;
 for(i=0u;i<n;i++){if(p[i]>127u)return 0;sum+=p[i];}
 if((sum&127u)!=127u)return 0;
 a->op=0x17u;a->slot=0u;a->nonce=(uint16_t)(p[5]|((uint16_t)p[6]<<7u));
 a->index=(uint16_t)(0x06u|(bba_a_valid?1u:0u));
 a->status=BBA_R_LOCKED;
 return 1;
}

static __attribute__((used,noinline)) uint32_t bbx_receipt_service(void)
{
 const uint8_t *p;uint32_t n,i,sum=0u;bba_reply a;
 uint8_t wire[15];int idle,blank=0,backup=0,accepted;
 if(!ota_frame_get(&p,&n))return 0u;
 if(n<4u||p[0]!=0x7Du||p[1]!=0x42u||p[2]!=0x42u||p[3]!=0x02u)return 0u;
 stageat_set_permissions();
 idle=!bb430_seq_running&&!bb40_preview.active&&!fm1_in.notes&&bb40_audio_idle();
 /* The project blankness and Mac-backup proofs are deliberately UNGRANTED
  * until an independently verified on-device policy exists. Neither a
  * packet nor a connected desktop is proof that either condition holds. */
 if(stageat_capability_request(p,n,&a)||stageat_status_request(p,n,&a)){
  accepted=1;
 }else{
  /* If this candidate were ever separately authorised to erase, make
   * Sample A ineligible BEFORE calling BEGIN (which erases immediately).
   * Rejecting or aborting after erasure must not revive the old audio. */
  if(n>=12u&&p[4]==0x11u&&stageat_storage.write_authorised&&blank&&backup)
   bba_a_valid=0u;
  accepted=bba_bbx1_receive(&stageat_transfer,&stageat_storage,p,n,
                           bb_ms(),idle,blank,backup,&a);
  if(accepted && n>=12u && p[4]==0x14u && a.status==BBA_R_VERIFIED)
   stageao_validate_boot(); /* full flash readback and CRC before playback */
 }
 if(!accepted)return 0u; /* foreign/unrecognised USB: other handlers own it */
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
