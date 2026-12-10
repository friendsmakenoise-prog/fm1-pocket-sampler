"""B222: exact FM835 sampler pair reuse, scoped to one audio render half."""
import hashlib
PARENT_SHA = 'b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7'
CANDIDATE_SHA = '50e4a824aedcad0dfa4fd22767d0c60cbf7ad5e0a7e701829c59cf5886fbb500'
CHANGES = (
('static int32_t bb_chop_render_voice(uint32_t track, bb_chop_voice_t *v, int32_t extra_gain_q15)\n{\n    uint32_t idx, frac, end_frame, left;', '''/* B222: decoded pair reuse is local to one bb_fm_render call. No NOR writes
 * or ready-state updates are made in the foreground render path. Separate
 * cache entries per track and current/tail; direction and absolute index
 * are part of the key. No cache survives a half, restore or audio restart. */
typedef struct {
    uint32_t key;
    int16_t s0,s1;
} bb222_pair_t;
_Static_assert(sizeof(bb222_pair_t)==8u,"B222 cache size");
static int32_t bb_chop_render_voice(uint32_t track, bb_chop_voice_t *v, int32_t extra_gain_q15, bb222_pair_t *pair)
{
    uint32_t idx, frac, end_frame, left, first, second;'''),
('''        s0=(int32_t)bb420_sample_at(track,rev);
        s1=(int32_t)bb420_sample_at(track,rev-1u);
    }else{
        s0 = (int32_t)bb420_sample_at(track, idx);
        s1 = (int32_t)bb420_sample_at(track, idx + 1u);
    }''','''        first=rev;second=rev-1u;
    }else{
        first=idx;second=idx+1u;
    }
    if(first<BB_CHOP_BREAK_FRAMES && second<BB_CHOP_BREAK_FRAMES &&
       track<BK9_N_SLOTS && bk9_slot_ready[track]){
        uint32_t key=(first<<1)|(uint32_t)(second<first);
        if(pair->key!=key){
            pair->s0=(int16_t)bb420_sample_at(track,first);
            pair->s1=(int16_t)bb420_sample_at(track,second);
            pair->key=key;
        }
        s0=pair->s0;s1=pair->s1;
    }else{
        /* Original missing-bank/out-of-range semantics; never cache them. */
        pair->key=0xffffffffu;
        s0=bb420_sample_at(track,first);s1=bb420_sample_at(track,second);
    }'''),
('static int32_t bb_chop_mix_one(int32_t synth)','static int32_t bb_chop_mix_one(int32_t synth, bb222_pair_t pairs[BB410_TRACKS][2])'),
('bb_chop_render_voice(t, &bb_chop_current[t], 32767)','bb_chop_render_voice(t, &bb_chop_current[t], 32767, &pairs[t][0])'),
('bb_chop_render_voice(t, &bb_chop_tail[t], g)','bb_chop_render_voice(t, &bb_chop_tail[t], g, &pairs[t][1])'),
('''    uint32_t stamp,now;
    bb212_work[0]=bb212_work[1]=bb212_work[2]=0u;''','''    uint32_t stamp,now;
    bb222_pair_t pairs[BB410_TRACKS][2];
    for(j=0u;j<BB410_TRACKS;j++){
        pairs[j][0].key=0xffffffffu;pairs[j][1].key=0xffffffffu;
    }
    bb212_work[0]=bb212_work[1]=bb212_work[2]=0u;'''),
)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def refine(s):
    if sha(s.encode())!=PARENT_SHA:raise RuntimeError('STOP B222 exact FM835 parent mismatch')
    for old,new in CHANGES:
        if s.count(old)!=1:raise RuntimeError('STOP B222 anchor '+old[:90])
        s=s.replace(old,new,1)
    old='s=bb_chop_mix_one(s);'
    if s.count(old)!=2:raise RuntimeError('STOP B222 mixer call count')
    s=s.replace(old,'s=bb_chop_mix_one(s,pairs);')
    if sha(s.encode())!=CANDIDATE_SHA:raise RuntimeError('STOP B222 candidate hash mismatch')
    return s
