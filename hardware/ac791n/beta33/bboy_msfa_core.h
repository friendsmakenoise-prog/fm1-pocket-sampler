/* SPDX-License-Identifier: Apache-2.0
 * Compact C port of the low-level msfa/Dexed DX7 voice path for B-Boy Beta 3.
 * See MSFA_PROVENANCE.md.
 */
#ifndef BBOY_MSFA_CORE_H
#define BBOY_MSFA_CORE_H
#include <stdint.h>

#define BB_MSFA_N 64u
#define BB_MSFA_LG_N 6u

typedef struct {
    int rates[4];
    int levels[4];
    int outlevel;
    int rate_scaling;
    int32_t level;
    int32_t targetlevel;
    int32_t inc;
    int32_t staticcount;
    uint8_t ix;
    uint8_t rising;
    uint8_t down;
    uint8_t initialised;
} bb_msfa_env_t;

typedef struct {
    int32_t level_in;
    int32_t gain_out;
    int32_t freq;
    int32_t phase;
} bb_msfa_op_t;

typedef struct {
    bb_msfa_env_t env[6];
    bb_msfa_op_t op[6];
    int32_t fb_buf[2];
    uint8_t algorithm;
    uint8_t feedback;
    uint8_t key;
    uint8_t held;
    uint8_t initialised;
} bb_msfa_voice_t;

void bb_msfa_voice_init(bb_msfa_voice_t *v, const uint8_t patch[155], uint8_t midi_note, uint8_t velocity);
void bb_msfa_voice_keyup(bb_msfa_voice_t *v);
uint8_t bb_msfa_voice_active(const bb_msfa_voice_t *v);
void bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N]);
uint8_t bb_msfa_algorithm_is_carrier(uint8_t algorithm, uint8_t op);
int32_t bb_msfa_gain_step(int32_t gain1, int32_t gain2);

#endif
