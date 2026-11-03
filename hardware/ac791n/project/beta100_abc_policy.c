/* SPDX-License-Identifier: GPL-3.0-only */
#include "beta100_abc_policy.h"
/* Operates on precisely one BBF1 sound slot; never probes adjacent sectors. */
int beta100_slot_classify(const bf_store *f,uint8_t slot)
{
    uint8_t part[256];uint32_t base,off,crc=0u;unsigned i;int all_erased=1,valid;
    if(!f||!f->read||slot>=BF_SLOTS)return B100_IO_ERROR;
    base=bf_address(slot);
    if(base<BF_BASE||base>BF_END-BF_SLOT_BYTES)return B100_IO_ERROR;
    for(off=0u;off<BF_SLOT_BYTES;off+=sizeof(part)){
        if(f->read(f->context,base+off,part,sizeof(part)))return B100_IO_ERROR;
        for(i=0u;i<sizeof(part);i++)if(part[i]!=0xffu){all_erased=0;break;}
    }
    if(all_erased)return B100_EMPTY;
    valid=bf_slot_valid(f,slot,&crc);
    return valid==1?B100_OWNED_VALID:(valid==0?B100_FOREIGN:B100_IO_ERROR);
}
