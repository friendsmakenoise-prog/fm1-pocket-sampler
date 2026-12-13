"""B215: local dry-bus mask; no new global or scanner changes."""
import hashlib
import beta214_dry_bus_transform as p
PARENT_SHA=p.PARENT_SHA
CANDIDATE_SHA="d48ba6e32e2fd79038e9062b7aba6b849c907fe5c2a7e010d4789a7df1a2639d"
OLD=p.OLD
NEW=p.NEW.replace('BB214_MARK','BB215_MARK').replace('B214 EXACT DRY BUS','B215 LOCAL DRY BUS').replace('/* B214:', '/* B215:').replace('static uint32_t bb214_dry_mask;\nstatic void bb214_prepare(void)','static uint32_t bb215_prepare(void)').replace('    bb214_dry_mask=mask;','    return mask;').replace('int64_t input)\n{','int64_t input,uint32_t dry_mask)\n{').replace('bb214_dry_mask','dry_mask')
def refine(s):
    s=p.once(s,OLD,NEW)
    s=p.once(s,'static int64_t bb76_insert_bus(uint32_t channel,int64_t input);','static int64_t bb76_insert_bus(uint32_t channel,int64_t input,uint32_t dry_mask);')
    s=p.once(s,'static int32_t bb_sample_mix_one(int32_t synth)','static int32_t bb_sample_mix_one(int32_t synth,uint32_t dry_mask)')
    s=p.once(s,'static int32_t bb_chop_mix_one(int32_t synth)','static int32_t bb_chop_mix_one(int32_t synth,uint32_t dry_mask)')
    for a,b in [('bb76_insert_bus(4u,drum_bus)','bb76_insert_bus(4u,drum_bus,dry_mask)'),('bb76_insert_bus(t,bus)','bb76_insert_bus(t,bus,dry_mask)'),('bb76_insert_bus(3u,bb686_gain_sample((int64_t)s,0u))','bb76_insert_bus(3u,bb686_gain_sample((int64_t)s,0u),dry_mask)'),('bb76_insert_bus(5u,bass_bus)','bb76_insert_bus(5u,bass_bus,dry_mask)'),('bb_sample_mix_one(s)','bb_sample_mix_one(s,dry_mask)')]:s=p.once(s,a,b)
    a='bb_chop_mix_one(s)'
    if s.count(a)!=2:raise RuntimeError("B215 chop mixer call site drift")
    s=s.replace(a,'bb_chop_mix_one(s,dry_mask)')
    return p.once(s,'        bb76_crush_prepare();\n        bb77_delay_prepare(bb430_bpm);','        bb76_crush_prepare();\n        const uint32_t dry_mask=bb215_prepare();\n        bb77_delay_prepare(bb430_bpm);')
def sha(b):return hashlib.sha256(b).hexdigest()
