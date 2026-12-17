#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#define BB_SAMPLE_PAD_COUNT 16u
#define BB_SAMPLE_EDGE_FADE 32u
#define BB_SAMPLE_RETRIGGER_FADE 64u
#define BB_SAMPLE_MIX_SHIFT 9
typedef struct {uint32_t phase_q16,step_q16,pending_step_q16,retrigger_rem;uint8_t active,pending;} bb_sample_voice_t;
typedef struct {bb_sample_voice_t voice[16];uint8_t vel[16],pending[16];uint32_t full[16];} State;
static State ref;
static uint8_t samples[16][512];static const uint8_t *BB_SAMPLE_DATA[16];static uint32_t BB_SAMPLE_LENGTH[16];static uint16_t bb631_pad_gain_q8[16];static uint8_t level,mute;
static int32_t bb53_gain_i32(int32_t x,uint32_t c){(void)c;return mute?0:(int32_t)(((int64_t)x*level)/100);}
static const int16_t BB420_ULAW_DECODE[256] = {
    -32124,-31100,-30076,-29052,-28028,-27004,-25980,-24956,-23932,-22908,-21884,-20860,-19836,-18812,-17788,-16764,
    -15996,-15484,-14972,-14460,-13948,-13436,-12924,-12412,-11900,-11388,-10876,-10364,-9852,-9340,-8828,-8316,
    -7932,-7676,-7420,-7164,-6908,-6652,-6396,-6140,-5884,-5628,-5372,-5116,-4860,-4604,-4348,-4092,
    -3900,-3772,-3644,-3516,-3388,-3260,-3132,-3004,-2876,-2748,-2620,-2492,-2364,-2236,-2108,-1980,
    -1884,-1820,-1756,-1692,-1628,-1564,-1500,-1436,-1372,-1308,-1244,-1180,-1116,-1052,-988,-924,
    -876,-844,-812,-780,-748,-716,-684,-652,-620,-588,-556,-524,-492,-460,-428,-396,
    -372,-356,-340,-324,-308,-292,-276,-260,-244,-228,-212,-196,-180,-164,-148,-132,
    -120,-112,-104,-96,-88,-80,-72,-64,-56,-48,-40,-32,-24,-16,-8,0,
    32124,31100,30076,29052,28028,27004,25980,24956,23932,22908,21884,20860,19836,18812,17788,16764,
    15996,15484,14972,14460,13948,13436,12924,12412,11900,11388,10876,10364,9852,9340,8828,8316,
    7932,7676,7420,7164,6908,6652,6396,6140,5884,5628,5372,5116,4860,4604,4348,4092,
    3900,3772,3644,3516,3388,3260,3132,3004,2876,2748,2620,2492,2364,2236,2108,1980,
    1884,1820,1756,1692,1628,1564,1500,1436,1372,1308,1244,1180,1116,1052,988,924,
    876,844,812,780,748,716,684,652,620,588,556,524,492,460,428,396,
    372,356,340,324,308,292,276,260,244,228,212,196,180,164,148,132,
    120,112,104,96,88,80,72,64,56,48,40,32,24,16,8,0,
};
#define bb_sample_voice S->voice
#define bb52_pad_velocity S->vel
#define bb52_pad_pending_velocity S->pending
#define bb164_velocity_full_q15 S->full
static void ref_start(uint32_t pad, uint32_t step_q16)
{
    State *S=&ref; bb_sample_voice_t *v;
    if (pad >= BB_SAMPLE_PAD_COUNT) return;
    v = &bb_sample_voice[pad];
    bb52_pad_velocity[pad]=bb52_pad_pending_velocity[pad];
    /* Identical to steady sample: (32767 * velocity) / 127.
     * Even velocity 255 remains within uint32_t/int32_t. */
    bb164_velocity_full_q15[pad]=
        (32767u*(uint32_t)bb52_pad_velocity[pad])/127u;
    v->phase_q16 = 0u;
    v->step_q16 = step_q16;
    v->pending_step_q16 = step_q16;
    v->retrigger_rem = 0u;
    v->pending = 0u;
    v->active = 1u;
}


static int64_t ref_one(void){State *S=&ref;uint32_t pad;int64_t drum_bus=0;
    for (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++) {
        bb_sample_voice_t *v = &bb_sample_voice[pad];
        const uint8_t *data;
        uint32_t frames, idx, frac, left;
        int32_t gain_q15 = 32767;
        int32_t s0, s1, x, sample24;
        uint8_t restart = 0u;

        if (!v->active)
            continue;

        data = BB_SAMPLE_DATA[pad];
        frames = BB_SAMPLE_LENGTH[pad];
        idx = v->phase_q16 >> 16;
        frac = v->phase_q16 & 0xFFFFu;

        if (idx + 1u >= frames) {
            if (v->pending)
                ref_start(pad, v->pending_step_q16);
            else {
                v->active = 0u;
                v->phase_q16 = 0u;
            }
            continue;
        }

        s0 = (int32_t)BB420_ULAW_DECODE[data[idx]];
        s1 = (int32_t)BB420_ULAW_DECODE[data[idx + 1u]];
        x = s0 + (int32_t)(((int64_t)(s1 - s0) * (int64_t)frac) >> 16);

        if (idx < BB_SAMPLE_EDGE_FADE)
            gain_q15 = (int32_t)(idx << 10);
        left = (frames - 1u) - idx;
        if (left < BB_SAMPLE_EDGE_FADE) {
            int32_t g = (int32_t)(left << 10);
            if (g < gain_q15) gain_q15 = g;
        }

        if (v->pending) {
            uint32_t r = v->retrigger_rem;
            int32_t rg;
            if (r > BB_SAMPLE_RETRIGGER_FADE) r = BB_SAMPLE_RETRIGGER_FADE;
            rg = (int32_t)(r << 9);
            gain_q15 = (int32_t)(((int64_t)gain_q15 * rg) >> 15);
            if (v->retrigger_rem)
                v->retrigger_rem--;
            if (!v->retrigger_rem)
                restart = 1u;
        }

        /* B164: most sustained pad frames are steady Q15. Reuse the
         * per-trigger exact integer quotient; no new rounding.
         * Edge/retrigger fades keep their own gain and truncation. */
        if(gain_q15==32767)
            gain_q15=(int32_t)bb164_velocity_full_q15[pad];
        else
            gain_q15=(gain_q15*(int32_t)bb52_pad_velocity[pad])/127;
        /* Separate kit balance from recorded per-hit velocity. */
        gain_q15=(int32_t)(((uint32_t)gain_q15*
                     (uint32_t)bb631_pad_gain_q8[pad]+128u)>>8);
        sample24 = (int32_t)(((int64_t)x * gain_q15) >> BB_SAMPLE_MIX_SHIFT);
        drum_bus += bb53_gain_i32(sample24,4u);

        if (restart)
            ref_start(pad, v->pending_step_q16);
        else
            v->phase_q16 += v->step_q16;
    }
return drum_bus;}
static void det_start(State *S,uint32_t pad, uint32_t step_q16)
{
    bb_sample_voice_t *v;
    if (pad >= BB_SAMPLE_PAD_COUNT) return;
    v = &bb_sample_voice[pad];
    bb52_pad_velocity[pad]=bb52_pad_pending_velocity[pad];
    /* Identical to steady sample: (32767 * velocity) / 127.
     * Even velocity 255 remains within uint32_t/int32_t. */
    bb164_velocity_full_q15[pad]=
        (32767u*(uint32_t)bb52_pad_velocity[pad])/127u;
    v->phase_q16 = 0u;
    v->step_q16 = step_q16;
    v->pending_step_q16 = step_q16;
    v->retrigger_rem = 0u;
    v->pending = 0u;
    v->active = 1u;
}


static int64_t det_one(State *S){uint32_t pad;int64_t drum_bus=0;
    for (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++) {
        bb_sample_voice_t *v = &bb_sample_voice[pad];
        const uint8_t *data;
        uint32_t frames, idx, frac, left;
        int32_t gain_q15 = 32767;
        int32_t s0, s1, x, sample24;
        uint8_t restart = 0u;

        if (!v->active)
            continue;

        data = BB_SAMPLE_DATA[pad];
        frames = BB_SAMPLE_LENGTH[pad];
        idx = v->phase_q16 >> 16;
        frac = v->phase_q16 & 0xFFFFu;

        if (idx + 1u >= frames) {
            if (v->pending)
                det_start(S,pad, v->pending_step_q16);
            else {
                v->active = 0u;
                v->phase_q16 = 0u;
            }
            continue;
        }

        s0 = (int32_t)BB420_ULAW_DECODE[data[idx]];
        s1 = (int32_t)BB420_ULAW_DECODE[data[idx + 1u]];
        x = s0 + (int32_t)(((int64_t)(s1 - s0) * (int64_t)frac) >> 16);

        if (idx < BB_SAMPLE_EDGE_FADE)
            gain_q15 = (int32_t)(idx << 10);
        left = (frames - 1u) - idx;
        if (left < BB_SAMPLE_EDGE_FADE) {
            int32_t g = (int32_t)(left << 10);
            if (g < gain_q15) gain_q15 = g;
        }

        if (v->pending) {
            uint32_t r = v->retrigger_rem;
            int32_t rg;
            if (r > BB_SAMPLE_RETRIGGER_FADE) r = BB_SAMPLE_RETRIGGER_FADE;
            rg = (int32_t)(r << 9);
            gain_q15 = (int32_t)(((int64_t)gain_q15 * rg) >> 15);
            if (v->retrigger_rem)
                v->retrigger_rem--;
            if (!v->retrigger_rem)
                restart = 1u;
        }

        /* B164: most sustained pad frames are steady Q15. Reuse the
         * per-trigger exact integer quotient; no new rounding.
         * Edge/retrigger fades keep their own gain and truncation. */
        if(gain_q15==32767)
            gain_q15=(int32_t)bb164_velocity_full_q15[pad];
        else
            gain_q15=(gain_q15*(int32_t)bb52_pad_velocity[pad])/127;
        /* Separate kit balance from recorded per-hit velocity. */
        gain_q15=(int32_t)(((uint32_t)gain_q15*
                     (uint32_t)bb631_pad_gain_q8[pad]+128u)>>8);
        sample24 = (int32_t)(((int64_t)x * gain_q15) >> BB_SAMPLE_MIX_SHIFT);
        drum_bus += bb53_gain_i32(sample24,4u);

        if (restart)
            det_start(S,pad, v->pending_step_q16);
        else
            v->phase_q16 += v->step_q16;
    }
return drum_bus;}
static uint32_t rng=1234567;static uint32_t r(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
int main(void){unsigned long long count=0;for(unsigned p=0;p<16;p++){BB_SAMPLE_DATA[p]=samples[p];for(unsigned j=0;j<512;j++)samples[p][j]=r();}
for(unsigned trial=0;trial<20000;trial++){memset(&ref,0,sizeof ref);level=r()%101;mute=r()%9==0;for(unsigned p=0;p<16;p++){BB_SAMPLE_LENGTH[p]=2+r()%511;bb631_pad_gain_q8[p]=r()%257;ref.pending[p]=r()%256;ref_start(p,32768+r()%98305);ref.voice[p].active=r()%2;ref.voice[p].phase_q16=(r()%BB_SAMPLE_LENGTH[p])<<16 | (r()&65535);ref.voice[p].pending=r()%2;ref.voice[p].retrigger_rem=r()%65;ref.voice[p].pending_step_q16=32768+r()%98305;ref.pending[p]=r()%256;}State detached=ref;int64_t out[64];for(unsigned i=0;i<64;i++)out[i]=det_one(&detached);for(unsigned i=0;i<64;i++){assert(out[i]==ref_one());count++;}assert(!memcmp(&ref,&detached,sizeof ref));}printf("PASS %llu frames; 20000 state comparisons; state=%zu output=%zu total=%zu\n",count,sizeof(State),64*sizeof(int64_t),sizeof(State)+64*sizeof(int64_t));}
