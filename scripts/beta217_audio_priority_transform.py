"""B217 cooperative audio priority and same-strip peak diagnostic, exact B212 parent."""
import hashlib
PARENT_SHA='5bd644b6d0e2d4c9ad9107e381ac8cf47dc0e162648ee815655ce71508d7af16'
CANDIDATE_SHA='b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7'
CHANGES=(
('        bb430_route_keys(notes);\n\n        if ((uint32_t)(now-last_adc)', '        bb430_route_keys(notes);\n        bb_audio_service(); /* B217: service before ADC/encoder work */\n\n        if ((uint32_t)(now-last_adc)'),
('        bb145_led_publish();\n        bb903_ui_service(notes);','        bb145_led_publish();\n        bb_audio_service(); /* B217: audio before LCD work */\n        bb903_ui_service(notes);'),
('           !bb903_dirty_mask && !bb903_prepared)\n            bb903_mark_full();','           !bb903_dirty_mask && !bb903_prepared)\n            bb903_dirty_mask|=(uint16_t)0x6604u; /* physical strips 2,9,10,13,14 */'),
('''    {char ctl[5],ops[5],mix[5],late[5],flip[5];
     bb212_num(ctl,bb212_peak[0]);bb212_num(ops,bb212_peak[1]);bb212_num(mix,bb212_peak[2]);
     bb212_num(late,bb212_late);bb212_num(flip,bb212_flip);
     bb903_text(px,sy,8u,32u,"CTL",0x94B5u,1);bb903_text(px,sy,32u,32u,ctl,0xFFFFu,1);
     bb903_text(px,sy,84u,32u,"OPS",0x94B5u,1);bb903_text(px,sy,108u,32u,ops,0xFFFFu,1);
     bb903_text(px,sy,160u,32u,"MIX",0x94B5u,1);bb903_text(px,sy,184u,32u,mix,0xFFFFu,1);''','''    {char ctl[5],ops[5],mix[5],total[5],late[5],flip[5];
     bb212_num(ctl,bb212_peak[0]);bb212_num(ops,bb212_peak[1]);bb212_num(mix,bb212_peak[2]);
     bb212_num(total,bb_fm_peak_us);
     bb212_num(late,bb212_late);bb212_num(flip,bb212_flip);
     /* No audio service between these reads and painting this physical strip. */
     bb903_text(px,sy,4u,32u,"CTL",0x94B5u,1);bb903_text(px,sy,24u,32u,ctl,0xFFFFu,1);
     bb903_text(px,sy,62u,32u,"OPS",0x94B5u,1);bb903_text(px,sy,82u,32u,ops,0xFFFFu,1);
     bb903_text(px,sy,120u,32u,"MIX",0x94B5u,1);bb903_text(px,sy,140u,32u,mix,0xFFFFu,1);
     bb903_text(px,sy,178u,32u,"TOT",0x94B5u,1);bb903_text(px,sy,198u,32u,total,0xFFFFu,1);'''),
)
def sha(b):return hashlib.sha256(b).hexdigest()
def refine(s):
    if sha(s.encode())!=PARENT_SHA:raise RuntimeError('B217 parent hash mismatch')
    for a,b in CHANGES:
        if s.count(a)!=1:raise RuntimeError('B217 anchor '+a[:90])
        s=s.replace(a,b,1)
    if sha(s.encode())!=CANDIDATE_SHA:raise RuntimeError('B217 output hash mismatch')
    return s
