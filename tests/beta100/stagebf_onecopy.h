/* Test-only substitute for stagebf_onecopy.h: NO flash or hardware access. */
#ifndef BBOY_BETA100_STUB_H
#define BBOY_BETA100_STUB_H
#include <stdint.h>
#define BF_SLOTS 3u
#define BF_SLOT_BYTES (19u*4096u)
#define BF_BASE 0x000A0000u
#define BF_END (BF_BASE+3u*BF_SLOT_BYTES)
typedef struct {
 void *context;int write_enabled;
 int (*read)(void*,uint32_t,uint8_t*,uint32_t);
 int (*erase4k)(void*,uint32_t);
 int (*program)(void*,uint32_t,const uint8_t*,uint32_t);
 void (*invalidate_playback)(void*,uint8_t);
} bf_store;
uint32_t bf_address(uint8_t slot);
int bf_slot_valid(const bf_store*,uint8_t,uint32_t*);
#endif
