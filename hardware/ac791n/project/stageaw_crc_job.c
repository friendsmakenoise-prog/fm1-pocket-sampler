#include "stageaw_crc_job.h"
#include "bbau_onecopy_tx.h"
#include <stddef.h>
static uint32_t word(const uint8_t *p){return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
void stageaw_crc_reset(stageaw_crc_job *j){
 if(!j)return;
 j->slot=0u;j->offset=0u;j->crc=0u;j->expected=0u;
 j->valid_mask=0u;j->failed_mask=0u;
}
static void next(stageaw_crc_job *j,int success){
 uint8_t bit=(uint8_t)(1u<<j->slot);
 if(success)j->valid_mask|=bit;
 else j->failed_mask|=bit;
 j->slot++;j->offset=0u;j->crc=0u;j->expected=0u;
}
uint8_t stageaw_crc_tick(stageaw_crc_job *j,stageaw_read_fn read,void *ctx){
 uint32_t base;uint8_t buf[STAGEAW_PAGE];
 if(!j||!read)return 0u;
 if(j->slot>=STAGEAW_COUNT)return STAGEAW_COMPLETE;
 base=bbau_base(j->slot);
 if(!base){next(j,0);return j->slot;}
 if(j->failed_mask&(1u<<j->slot)){next(j,0);return j->slot;}
 if(j->offset==0u){
  if(read(ctx,base,buf,20u)||word(buf)!=BBA_MAGIC||
     word(buf+4u)!=BBA_VERSION||word(buf+8u)!=STAGEAW_BYTES||
     word(buf+16u)!=BBA_SAMPLE_RATE){next(j,0);return j->slot;}
  j->expected=word(buf+12u);
 }
 if(read(ctx,base+BBA_HEADER+j->offset,buf,STAGEAW_PAGE)){
  next(j,0);return j->slot;
 }
 j->crc=bbau_crc32(j->crc,buf,STAGEAW_PAGE);
 j->offset+=STAGEAW_PAGE;
 if(j->offset==STAGEAW_BYTES)next(j,j->crc==j->expected);
 return j->slot;
}
void stageaw_crc_invalidate(stageaw_crc_job *j,uint8_t slot){
 if(!j||slot>=STAGEAW_COUNT)return;
 j->valid_mask&=(uint8_t)~(1u<<slot);
 /* Don't revalidate a partially overwritten slot during an upload. */
 j->failed_mask|=(uint8_t)(1u<<slot);
}
void stageaw_crc_committed(stageaw_crc_job *j,uint8_t slot){
 if(!j||slot>=STAGEAW_COUNT)return;
 j->failed_mask&=(uint8_t)~(1u<<slot);
 j->valid_mask|=(uint8_t)(1u<<slot);
}
