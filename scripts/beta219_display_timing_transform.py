"""B219: exact B217 source, zero-based half-open line edits, pinned input and output."""
import hashlib
PARENT_SHA="b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7"
CANDIDATE_SHA="b9c3d1cd1a9809cfb1605bbf1cd70224c2f5f3aa7ae36379fac988eb31a30c87"
EDITS=[
 [
  339,
  339,
  "static const char BB219_MARK[] __attribute__((used))=\"B219 STRIP SNAPSHOT TIMING\";\nstatic uint32_t bb219_last_exit,bb219_gap,bb219_lcd;\nstatic uint32_t bb219_drawn_phase[3],bb219_drawn_gap,bb219_drawn_lcd,bb219_snapshot_tick;\nstatic uint8_t bb219_exit_valid;\n"
 ],
 [
  342,
  342,
  "    bb219_gap=bb219_lcd=0u;bb219_exit_valid=0u;\n"
 ],
 [
  1180,
  1180,
  "    bb219_exit_valid=0u;\n"
 ],
 [
  2307,
  2307,
  "    {uint32_t entry=fm1_ticks(),gap=entry-bb219_last_exit;\n     if(bb219_exit_valid && gap>bb219_gap)bb219_gap=gap;\n     bb219_last_exit=entry;bb219_exit_valid=1u;}\n"
 ],
 [
  2323,
  2323,
  "    bb219_last_exit=fm1_ticks();\n"
 ],
 [
  5356,
  5359,
  "           bb591_drawn_us!=bb_fm_peak_us || bb212_drawn_late!=bb212_late || bb212_drawn_flip!=bb212_flip ||\n           bb219_drawn_gap!=bb219_gap || bb219_drawn_lcd!=bb219_lcd) &&\n           !bb903_dirty_mask && !bb903_prepared &&\n           (uint32_t)(fm1_ticks()-bb219_snapshot_tick)>=250000u*FM1_TICKS_PER_US)\n            bb903_dirty_mask|=(uint16_t)0x6304u; /* strips 2,8,9,13,14 */\n"
 ],
 [
  5368,
  5373,
  "    /* Capture once on the phase strip; dependent strips always redraw from it. */\n    if(sy==32u){\n        for(i=0u;i<3u;i++)bb219_drawn_phase[i]=bb212_peak[i];\n        bb591_drawn_us=bb_fm_peak_us;bb591_drawn_active=bb59_peak_active;bb591_drawn_held=bb59_peak_held;\n        bb212_drawn_late=bb212_late;bb212_drawn_flip=bb212_flip;\n        bb219_drawn_gap=bb219_gap;bb219_drawn_lcd=bb219_lcd;bb219_snapshot_tick=fm1_ticks();\n        bb903_dirty_mask|=(uint16_t)0x6200u; /* strips 9,13,14 */\n    }\n    if(sy==32u){char ctl[5],ops[5],mix[5],total[5];\n     bb212_num(ctl,bb219_drawn_phase[0]);bb212_num(ops,bb219_drawn_phase[1]);bb212_num(mix,bb219_drawn_phase[2]);\n     bb212_num(total,bb591_drawn_us);\n"
 ],
 [
  5377,
  5379,
  "    }\n    if(sy==144u){char late[5],flip[5];\n     bb212_num(late,bb212_drawn_late);bb212_num(flip,bb212_drawn_flip);\n     bb903_text(px,sy,8u,148u,\"LATE\",0xF800u,1);bb903_text(px,sy,40u,148u,late,0xFFFFu,1);\n     bb903_text(px,sy,100u,148u,\"FLIP\",0xF800u,1);bb903_text(px,sy,132u,148u,flip,0xFFFFu,1);\n"
 ],
 [
  5392,
  5395,
  "    bb903_text(px,sy,8u,132u,\"HELD\",0x94B5u,1);bb903_text(px,sy,51u,132u,held,0x07E0u,1);\n    bb903_text(px,sy,99u,132u,\"PRINT\",0x94B5u,1);bb903_text(px,sy,151u,132u,count,0x07E0u,1);\n    bb903_text(px,sy,174u,132u,bb61_oct_label(),0x07E0u,1);\n"
 ],
 [
  5398,
  5410,
  "    if(sy==208u){\n        char peak[5],ap[2],hp[2];\n        uint32_t av=bb591_drawn_active,hv=bb591_drawn_held;\n"
 ],
 [
  5412,
  5418,
  "        ap[0]=(char)('0'+av);ap[1]=0;hp[0]=(char)('0'+hv);hp[1]=0;\n        bb212_num(peak,bb591_drawn_us);\n        bb903_text(px,sy,8u,212u,\"VPEK\",0x07E0u,1);\n        bb903_text(px,sy,47u,212u,ap,0xFFFFu,1);\n        bb903_text(px,sy,75u,212u,\"HPEK\",0x07E0u,1);\n        bb903_text(px,sy,114u,212u,hp,0xFFFFu,1);\n        bb903_text(px,sy,144u,212u,\"FMUS\",0x07E0u,1);\n        bb903_text(px,sy,185u,212u,peak,0x07E0u,1);\n"
 ],
 [
  5419,
  5428,
  "    if(sy==224u){char gap[5],lcd[5];\n        bb212_num(gap,bb219_drawn_gap/FM1_TICKS_PER_US);\n        bb212_num(lcd,bb219_drawn_lcd/FM1_TICKS_PER_US);\n        bb903_text(px,sy,8u,228u,\"GAP\",0x94B5u,1);bb903_text(px,sy,40u,228u,gap,0xFFFFu,1);\n        bb903_text(px,sy,100u,228u,\"LCD\",0x94B5u,1);bb903_text(px,sy,132u,228u,lcd,0xFFFFu,1);\n"
 ],
 [
  8419,
  8420,
  "    uint32_t i,sy=strip*BB903_STRIP_H,t0=fm1_ticks(); uint16_t *px=bb903_strip[buf&1u];\n"
 ],
 [
  8434,
  8434,
  "    {uint32_t elapsed=fm1_ticks()-t0;if(elapsed>bb219_lcd)bb219_lcd=elapsed;}\n"
 ]
]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def refine(s):
    if sha(s.encode())!=PARENT_SHA:raise RuntimeError("B219 exact parent mismatch")
    lines=s.splitlines(keepends=True)
    if len(lines)!=8959:raise RuntimeError("B219 parent line geometry")
    for a,b,replacement in reversed(EDITS):
        lines[a:b]=replacement.splitlines(keepends=True)
    out="".join(lines)
    if sha(out.encode())!=CANDIDATE_SHA:raise RuntimeError("B219 output SHA mismatch")
    return out
