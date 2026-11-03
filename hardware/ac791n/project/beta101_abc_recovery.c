/* SPDX-License-Identifier: GPL-3.0-only
 * B-BOY Beta 1.0.1: recoverable-when-marked one-copy A/B/C upload.
 * This file is included in Beta101's FM808-derived single translation unit,
 * after beta100_abc_policy.c and Stage BI's guarded physical NOR callbacks.
 * Does NOT make replacement power-fail atomic: a cut between erase and marker
 * programming remains unknown/FOREIGN and will be LOCKED, never auto-erased.
 */
#define B101_MARK_OFFSET 32u /* unused BBF1 header padding 28..1023 */
#define B101_MARK_BYTES 16u
#define B101_BEGIN_RECOVER 0x2Bu
#define B101_INTERRUPTED 3
static void beta101_marker(uint8_t *p,uint8_t slot)
{
 uint32_t crc;unsigned i;
 p[0]='B';p[1]='B';p[2]='R';p[3]='1';
 p[4]=slot;p[5]=(uint8_t)(slot^0xffu);p[6]=0xa5u;p[7]=0x5au;
 crc=bf_crc32(0u,p,8u);
 for(i=0;i<4u;i++)p[8u+i]=(uint8_t)(crc>>(8u*i));
 p[12]=0xb1u;p[13]=0x01u;p[14]=0xc7u;p[15]=0x38u;
}
static int beta101_eq(const uint8_t*a,const uint8_t*b,unsigned n)
{
 unsigned i;uint8_t different=0u;
 for(i=0u;i<n;i++)different|=(uint8_t)(a[i]^b[i]);
 return different==0u;
}
static int beta101_slot_state(const bf_store *store,uint8_t slot)
{
 uint8_t actual[B101_MARK_BYTES],expected[B101_MARK_BYTES];int state;
 state=beta100_slot_classify(store,slot);
 if(state!=B100_FOREIGN)return state;
 if(!store||!store->read||slot>=BF_SLOTS)return B100_IO_ERROR;
 if(store->read(store->context,bf_address(slot)+B101_MARK_OFFSET,
                actual,B101_MARK_BYTES))return B100_IO_ERROR;
 beta101_marker(expected,slot);
 return beta101_eq(actual,expected,B101_MARK_BYTES)?B101_INTERRUPTED:B100_FOREIGN;
}
/* Called by the physical firmware adapter for every 4-KiB sample erase.
 * Claim a freshly erased slot immediately, BEFORE DATA/ACK. Every other
 * erase is unchanged. Never cross out of the exact A/B/C allocation.
 * The caller supplies the already reviewed Stage BI erase/program drivers.
 */
static int beta101_erase_and_mark(void *ctx,uint32_t off,
   int (*erasefn)(void*,uint32_t),
   int (*programfn)(void*,uint32_t,const uint8_t*,uint32_t))
{
 uint8_t mark[B101_MARK_BYTES];uint32_t delta;uint8_t slot;
 if(!erasefn||!programfn||off<BF_BASE||off>BF_END-BF_SECTOR||
     (off&(BF_SECTOR-1u)))return -1;
 delta=off-BF_BASE;
 if(erasefn(ctx,off))return -1;
 if(delta%BF_SLOT_BYTES!=0u)return 0;
 slot=(uint8_t)(delta/BF_SLOT_BYTES);
 if(slot>=BF_SLOTS)return -1;
 beta101_marker(mark,slot);
 return programfn(ctx,off+B101_MARK_OFFSET,mark,B101_MARK_BYTES)?-1:0;
}
