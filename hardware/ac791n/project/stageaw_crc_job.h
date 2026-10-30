/* Stage AW: bounded post-boot CRC for one-copy Sample A/B/C flash slots.
 * Firmware boot does NO whole-sample CRC sweep. Review build: write-locked.
 * One tick reads at most a 20-byte header plus one 256-byte audio page.
 */
#ifndef STAGEAW_CRC_JOB_H
#define STAGEAW_CRC_JOB_H
#include <stdint.h>
#define STAGEAW_COUNT 3u
#define STAGEAW_PAGE 256u
#define STAGEAW_BYTES 76800u
#define STAGEAW_COMPLETE 3u
typedef int (*stageaw_read_fn)(void *,uint32_t,uint8_t *,uint32_t);
typedef struct {
 uint32_t offset,crc,expected;
 uint8_t slot,valid_mask,failed_mask;
} stageaw_crc_job;
void stageaw_crc_reset(stageaw_crc_job *job);
/* Returns the number of sample slots fully handled so far (0..3).
 * An invalid header or failed read never makes a sample playable.
 */
uint8_t stageaw_crc_tick(stageaw_crc_job *job,stageaw_read_fn read,void *ctx);
void stageaw_crc_invalidate(stageaw_crc_job *job,uint8_t slot);
void stageaw_crc_committed(stageaw_crc_job *job,uint8_t slot);
#endif
