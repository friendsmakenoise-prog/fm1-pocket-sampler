"""B224: avoid unused peak detectors, retain low-pass history and gain controller."""
import hashlib
PARENT_SHA='b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7'
CANDIDATE_SHA='df880c7b11995c6dc1252929a818769ef98f4da1f13a5b5965400096af199fa0'
OLD='''    int32_t x=(int32_t)(*music>>12),high;
    uint16_t m,d;
    bb87_low+=(x-bb87_low)>>6; /* detector HP only */
    high=x-bb87_low;
    m=bb87_abs16(high);
    {uint16_t floor=(uint16_t)(bb87_abs16(x)>>2);
     if(floor>m)m=floor;}
    d=bb87_abs16((int32_t)(*drums>>12));
    if(m>bb87_peak[0])bb87_peak[0]=m;
    if(d>bb87_peak[1])bb87_peak[1]=d;
'''
NEW='''    int32_t x=(int32_t)(*music>>12);
    /* B224: keep HP history warm, including during sidechain mode.
     * Peak windows are consumed/reset every 64 frames. Settings change
     * in the foreground outside the 256-frame render half. */
    bb87_low+=(x-bb87_low)>>6;
    if(!bb87_mode && bb74_master_comp){
        uint16_t m=bb87_abs16(x-bb87_low);
        uint16_t floor=(uint16_t)(bb87_abs16(x)>>2);
        if(floor>m)m=floor;
        if(m>bb87_peak[0])bb87_peak[0]=m;
    }
    if(bb74_comp[4]){
        uint16_t d=bb87_abs16((int32_t)(*drums>>12));
        if(d>bb87_peak[1])bb87_peak[1]=d;
    }
'''
def sha(raw):return hashlib.sha256(raw).hexdigest()
def refine(s):
    if sha(s.encode())!=PARENT_SHA or s.count(OLD)!=1:raise RuntimeError('STOP B224 exact FM835 source mismatch')
    out=s.replace(OLD,NEW,1)
    if sha(out.encode())!=CANDIDATE_SHA:raise RuntimeError('STOP B224 candidate hash mismatch')
    return out
