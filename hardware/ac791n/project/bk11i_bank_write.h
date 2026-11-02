/* SPDX-License-Identifier: GPL-3.0-only
 * BK11I: OFFLINE-SIMULATED 8KiB one-copy NOR replacement engine.
 * Production builds cannot call erase/program: compile-time gate in C.
 * No physical flash allocation, USB dispatch or firmware updater.
 */
#ifndef BBOY_BK11I_BANK_WRITE_H
#define BBOY_BK11I_BANK_WRITE_H
#include <stdint.h>
#include <stddef.h>
#define BK11I_BYTES 8192u
#define BK11I_PAGE 256u
#define BK11I_PAGES 32u
#define BK11I_SECTOR 4096u
#define BK11I_OK 0
#define BK11I_STOP (-1)
#define BK11I_LOCKED (-2)
#define BK11I_CORRUPT (-3)
#define BK11I_ORDER (-4)
#define BK11I_NOT_READY (-5)
typedef struct {
  void *context;
  uint32_t base;
  const uint8_t *mapped; /* stable plain XIP, supplied by a future audited adapter */
  int (*read)(void*,uint32_t,uint8_t*,uint32_t);
  int (*erase4k)(void*,uint32_t);
  int (*program)(void*,uint32_t,const uint8_t*,uint32_t);
  int (*invalidate_custom_playback)(void*); /* dismount old bank BEFORE erasing */
  int owner_certified; /* not sufficient alone: production compile lock remains */
} bk11i_flash;
typedef struct {
  bk11i_flash flash;
  uint32_t expected_crc;
  uint32_t rolling_crc;
  unsigned next_page;
  unsigned active;
  unsigned verified;
} bk11i_session;
/* Returns LOCKED in all production builds, even if caller forges flags.
 * Host simulator requires idle, physical gesture, Mac backup and verified
 * positive ownership; a replacement destroys its previous NOR bank.
 */
int bk11i_begin(bk11i_session *s, const bk11i_flash *flash,
    uint32_t expected_crc, int idle, int physical_gesture,
    int backed_up_on_mac, int explicit_replace);
int bk11i_page(bk11i_session *s, unsigned index, const uint8_t page[BK11I_PAGE]);
int bk11i_verify(bk11i_session *s);
void bk11i_abort(bk11i_session *s);
#endif
