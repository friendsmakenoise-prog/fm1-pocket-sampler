"""B220 exact FM835 parent: two display-only edits; no new static state."""
import hashlib
PARENT_SHA="b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7"
CANDIDATE_SHA="73ec6c9f9e7b354f31c453a16fd5599a3c8926d64f33039236d3e5ee67535fc5"
EDITS=[
 [
  5358,
  5359,
  "            bb903_dirty_mask|=(uint16_t)0x4304u; /* B220: physical strips 2,8,9,14 */\n"
 ],
 [
  5361,
  5430,
  "static void bb49_render_perf(uint16_t *px,uint32_t sy)\n{\n    char gate[4],held[4],count[4];uint32_t i,n=0u;\n    for(i=0u;i<BB49_NOTES;i++)if(bb49_physical&(1u<<i))++n;\n    bb40_num3(gate,bb49_gate);bb40_num3(held,n);bb40_num3(count,bb49_print_count);\n    bb903_rect(px,sy,0u,0u,240u,5u,0xF81Fu);\n    bb903_text(px,sy,8u,9u,\"SYNTH PERFORMANCE\",0xF81Fu,2);\n    if(sy==32u){\n     char ctl[5],ops[5],mix[5],total[5];\n     bb591_drawn_active=bb59_peak_active;bb591_drawn_held=bb59_peak_held;\n     bb591_drawn_us=bb_fm_peak_us;bb212_drawn_late=bb212_late;bb212_drawn_flip=bb212_flip;\n     bb903_dirty_mask|=(uint16_t)0x4200u; /* B220: redraw dependent strips 9,14 */\n     bb212_num(ctl,bb212_peak[0]);bb212_num(ops,bb212_peak[1]);bb212_num(mix,bb212_peak[2]);\n     bb212_num(total,bb591_drawn_us);\n     /* No audio service between these reads and painting this physical strip. */\n     bb903_text(px,sy,4u,32u,\"CTL\",0x94B5u,1);bb903_text(px,sy,24u,32u,ctl,0xFFFFu,1);\n     bb903_text(px,sy,62u,32u,\"OPS\",0x94B5u,1);bb903_text(px,sy,82u,32u,ops,0xFFFFu,1);\n     bb903_text(px,sy,120u,32u,\"MIX\",0x94B5u,1);bb903_text(px,sy,140u,32u,mix,0xFFFFu,1);\n     bb903_text(px,sy,178u,32u,\"TOT\",0x94B5u,1);bb903_text(px,sy,198u,32u,total,0xFFFFu,1);\n    }\n    if(sy==144u){char late[5],flip[5];\n     bb212_num(late,bb212_drawn_late);bb212_num(flip,bb212_drawn_flip);\n     bb903_text(px,sy,8u,148u,\"LATE\",0xF800u,1);bb903_text(px,sy,40u,148u,late,0xFFFFu,1);\n     bb903_text(px,sy,100u,148u,\"FLIP\",0xF800u,1);bb903_text(px,sy,132u,148u,flip,0xFFFFu,1);\n    }\n    bb903_text(px,sy,8u,53u,\"MODE\",0x94B5u,1);bb903_text(px,sy,55u,53u,bb49_modes[bb49_mode],0x07FFu,2);\n    bb903_text(px,sy,8u,83u,\"CHORD\",0x94B5u,1);bb903_text(px,sy,65u,83u,bb49_chords[bb49_chord],0xFFFFu,2);\n    if(bb49_chord==1u || bb49_chord==4u){\n        static const uint8_t J[7]={7u,2u,2u,2u,18u,18u,12u};\n        uint32_t r,c;\n        for(r=0u;r<7u;r++)for(c=0u;c<5u;c++)\n            if(J[r]&(1u<<(4u-c)))\n                bb903_rect(px,sy,89u+c*2u,83u+r*2u,2u,2u,0xFFFFu);\n    }\n    bb903_text(px,sy,8u,113u,\"ARP\",0x94B5u,1);bb903_text(px,sy,47u,113u,bb49_patterns[bb49_pattern],0x07FFu,1);\n    bb903_text(px,sy,100u,113u,bb49_rates[bb49_rate],0xFFFFu,1);\n    bb903_text(px,sy,165u,113u,\"GATE\",0x94B5u,1);bb903_text(px,sy,202u,113u,gate,0xFFFFu,1);\n    bb903_text(px,sy,8u,132u,\"HELD\",0x94B5u,1);bb903_text(px,sy,51u,132u,held,0x07E0u,1);\n    bb903_text(px,sy,99u,132u,\"PRINT\",0x94B5u,1);bb903_text(px,sy,151u,132u,count,0x07E0u,1);\n    bb903_text(px,sy,174u,132u,bb61_oct_label(),0x07E0u,1);\n    bb903_text(px,sy,8u,169u,\"K1 MODE K2 CHORD K3 RATE\",0xFFFFu,1);\n    bb903_text(px,sy,8u,185u,\"K4 GATE PRESETS ARP PAT\",0xFFFFu,1);\n    bb903_text(px,sy,8u,201u,\"HOLD 2-6 KEYS + SEL USER\",0x07E0u,1);\n    if(sy==224u){\n        char peak[5],ap[2],hp[2];\n        uint32_t av=bb591_drawn_active,hv=bb591_drawn_held;\n        if(av>BB55_POLY_VOICES)av=BB55_POLY_VOICES;\n        if(hv>BB55_POLY_VOICES)hv=BB55_POLY_VOICES;\n        ap[0]=(char)('0'+av);ap[1]=0;\n        hp[0]=(char)('0'+hv);hp[1]=0;\n        bb212_num(peak,bb591_drawn_us);\n        bb903_text(px,sy,8u,228u,\"VPEK\",0x07E0u,1);\n        bb903_text(px,sy,47u,228u,ap,0xFFFFu,1);\n        bb903_text(px,sy,75u,228u,\"HPEK\",0x07E0u,1);\n        bb903_text(px,sy,114u,228u,hp,0xFFFFu,1);\n        bb903_text(px,sy,144u,228u,\"FMUS\",0x07E0u,1);\n        bb903_text(px,sy,185u,228u,peak,0x07E0u,1);\n    }\n}\n"
 ]
]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def refine(s):
    if sha(s.encode())!=PARENT_SHA:raise RuntimeError("B220 exact parent mismatch")
    lines=s.splitlines(keepends=True)
    for a,b,replacement in reversed(EDITS):
        lines[a:b]=replacement.splitlines(keepends=True)
    out="".join(lines)
    if sha(out.encode())!=CANDIDATE_SHA:raise RuntimeError("B220 output SHA mismatch")
    return out
