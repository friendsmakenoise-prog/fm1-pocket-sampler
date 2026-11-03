/* SPDX-License-Identifier: GPL-3.0-only
 * B-Boy Beta 1.0.0: on-device classification BEFORE any sample erase.
 * Any occupied, unrecognised, interrupted or CRC-damaged slot is FOREIGN.
 */
#ifndef BBOY_BETA100_ABC_POLICY_H
#define BBOY_BETA100_ABC_POLICY_H
#include "stagebf_onecopy.h"
enum { B100_EMPTY=0, B100_OWNED_VALID=1, B100_FOREIGN=2, B100_IO_ERROR=-1 };
int beta100_slot_classify(const bf_store *flash, uint8_t slot);
/* Existing BBX2 BEGIN (0x21) is blank-only. These are NEW explicit intents. */
#define B100_BEGIN_BACKUP_REPLACE 0x29u
#define B100_BEGIN_REPLACE_ANYWAY 0x2Au
#endif
