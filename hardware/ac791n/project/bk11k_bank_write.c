/* SPDX-License-Identifier: GPL-3.0-only
 * BK11I one-copy bank writer. Simulation uses the exact erase/program/read
 * callback interface; production always returns LOCKED before any write.
 * When storage is eventually certified, explicitly review and replace the
 * compile-time lock as a separate, owner-approved firmware revision.
 */
#include "bk11i_bank_write.h"
#include "bk11b_bank.h"
static uint32_t bk11i_crc(uint32_t c,const uint8_t *data,unsigned n)
{
    unsigned i,j;c=~c;
    for(i=0u;i<n;i++){
        c^=data[i];
        for(j=0u;j<8u;j++)c=(c>>1u)^(0xedb88320u&(0u-(c&1u)));
    }
    return ~c;
}
void bk11i_abort(bk11i_session *s)
{
    if(s){s->active=0u;s->verified=0u;s->next_page=0u;}
}
int bk11i_begin(bk11i_session *s,const bk11i_flash *f,
    uint32_t expected_crc,int idle,int physical_gesture,
    int backed_up_on_mac,int explicit_replace)
{
    if(!s)return BK11I_STOP;
    bk11i_abort(s);
#if !defined(BK11K_PHYSICAL_BACKEND) || BK11K_PHYSICAL_BACKEND != 1
    (void)f;(void)expected_crc;(void)idle;(void)physical_gesture;
    (void)backed_up_on_mac;(void)explicit_replace;
    /* Both 4 KiB erases are UNREACHABLE in production firmware. */
    return BK11I_LOCKED;
#else
    if(!f||!f->owner_certified||!idle||!physical_gesture||
       !backed_up_on_mac||!explicit_replace||!f->read||!f->erase4k||
       !f->program||!f->mapped||!f->invalidate_custom_playback)return BK11I_LOCKED;
    /* BK11K owner-authorised two-sector B-Boy allocation. Never use
     * original SLOOP firmware while this namespace contains a bank. */
    if(f->base!=0x000D9000u || f->owner_certified!=1)return BK11I_LOCKED;
    /* Device's current NOR voices must be dismounted first. New notes now
     * select FM808 ROM voices until a verified bank is mounted at idle. */
    if(f->invalidate_custom_playback(f->context)!=0)return BK11I_STOP;
    s->flash=*f;
    s->expected_crc=expected_crc;
    s->rolling_crc=0u;
    if(f->erase4k(f->context,f->base)!=0 ||
       f->erase4k(f->context,f->base+4096u)!=0){
        bk11i_abort(s);return BK11I_STOP;
    }
    s->active=1u;
    return BK11I_OK;
#endif
}
int bk11i_page(bk11i_session *s,unsigned index,const uint8_t page[BK11I_PAGE])
{
#if !defined(BK11K_PHYSICAL_BACKEND) || BK11K_PHYSICAL_BACKEND != 1
    (void)s;(void)index;(void)page;
    return BK11I_LOCKED;
#else
    if(!s||!s->active||!page)return BK11I_NOT_READY;
    if(index!=s->next_page||index>=BK11I_PAGES)return BK11I_ORDER;
    if(s->flash.program(s->flash.context,s->flash.base+index*BK11I_PAGE,
                        page,BK11I_PAGE)!=0){bk11i_abort(s);return BK11I_STOP;}
    s->rolling_crc=bk11i_crc(s->rolling_crc,page,BK11I_PAGE);
    s->next_page++;
    return BK11I_OK;
#endif
}
int bk11i_verify(bk11i_session *s)
{
#if !defined(BK11K_PHYSICAL_BACKEND) || BK11K_PHYSICAL_BACKEND != 1
    (void)s;return BK11I_LOCKED;
#else
    uint8_t part[BK11I_PAGE];uint32_t crc=0u,i;bk11b_bank check;
    if(!s||!s->active||s->next_page!=BK11I_PAGES)return BK11I_NOT_READY;
    if(s->rolling_crc!=s->expected_crc){bk11i_abort(s);return BK11I_CORRUPT;}
    for(i=0u;i<BK11I_PAGES;i++){
        unsigned j;
        if(s->flash.read(s->flash.context,s->flash.base+i*BK11I_PAGE,
                         part,BK11I_PAGE)!=0){bk11i_abort(s);return BK11I_STOP;}
        for(j=0u;j<BK11I_PAGE;j++)
            if(part[j]!=s->flash.mapped[i*BK11I_PAGE+j]){
                bk11i_abort(s);return BK11I_CORRUPT;
            }
        crc=bk11i_crc(crc,part,BK11I_PAGE);
    }
    if(crc!=s->expected_crc ||
       bk11b_bank_validate(s->flash.mapped,BK11I_BYTES,&check)!=0){
        bk11i_abort(s);return BK11I_CORRUPT;
    }
    s->verified=1u;
    s->active=0u;
    return BK11I_OK;
#endif
}
