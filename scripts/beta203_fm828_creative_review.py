#!/usr/bin/env python3
"""B203 creative UI from exact audited B201/FM827. NO FWSC or device access."""
from pathlib import Path
import argparse,hashlib,io,json,re,sys,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools"),str(ROOT/"companion")]
DEST=ROOT/"hardware/ac791n/build/beta203_fm828_creative_review"
PROJECT=ROOT/"hardware/ac791n/project"
SOURCE="B203_FM828_CREATIVE_REVIEW_ONLY_DO_NOT_FLASH.c"
AUDIO="beta203_boot_audio.inc"
UI="beta203_boot_ui.inc"
PARENT_SHA="6acfbc84df5d119db2fabc42d356a9bd085fe5eb7d1e08b82d83bb50a81aea1a"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B203: "+msg)
def once(s,old,new):
    need(s.count(old)==1,"missing/ambiguous anchor: "+old[:100])
    return s.replace(old,new,1)
def refine(s):
    s=once(s,'#include "beta201_boot_audio.inc"','#include "'+AUDIO+'"')
    s=once(s,'#include "beta201_boot_ui.inc"','#include "'+UI+'"')
    need(s.count("0x10C5u")==3,"B201 background anchors")
    s=s.replace("0x10C5u","0x0000u")
    # Runtime-only per-slice flags. Do not change BBP1/BBP2 or old gain fields.
    s=once(s,"    uint8_t active;\n} bb_chop_voice_t;",
        """    uint32_t start_frame;
    uint8_t active,mode,key,owner;
} bb_chop_voice_t;
#define BB203_REV 1u
#define BB203_GATE 2u
#define BB203_LIVE 1u
#define BB203_SEQ 2u
static uint8_t bb203_modes[BB410_TRACKS][BB_CHOP_COUNT];
static uint32_t bb203_off[BB410_TRACKS];
static uint8_t bb203_drum_pending;""")
    s=once(s,"    v->active = 0u;\n}\n\nstatic void bb_chop_stop",
        "    v->active = 0u;v->mode=0u;v->owner=0u;v->key=0u;v->start_frame=0u;\n}\n\nstatic void bb_chop_stop")
    a="static void bb_chop_stop(void)"
    s=once(s,a,"""static void bb203_release(uint32_t t)
{
    if(t>=BB410_TRACKS || !bb_chop_current[t].active ||
       !(bb_chop_current[t].mode&BB203_GATE))return;
    bb_chop_tail[t]=bb_chop_current[t];
    bb_chop_tail_fade[t]=BB_CHOP_CROSSFADE;
    bb_chop_voice_clear(&bb_chop_current[t]);
}
static void bb203_release_live(uint32_t selected,uint32_t notes)
{
    uint32_t t;
    for(t=0u;t<BB410_TRACKS;t++){
        bb_chop_voice_t *v=&bb_chop_current[t];
        if(v->active && v->owner==BB203_LIVE &&
           (v->mode&BB203_GATE) &&
           (t!=selected || v->key>=BB_CHOP_COUNT || !(notes&(1u<<v->key))))
            bb203_release(t);
    }
}
static void bb203_seq_off(uint32_t tick,uint32_t all)
{
    uint32_t t;
    for(t=0u;t<BB410_TRACKS;t++)
        if(bb_chop_current[t].owner==BB203_SEQ &&
           (all || (int32_t)(tick-bb203_off[t])>=0))
            bb203_release(t);
}
static void bb203_clear_modes(void)
{
    uint32_t t,k;
    for(t=0u;t<BB410_TRACKS;t++)
        for(k=0u;k<BB_CHOP_COUNT;k++)bb203_modes[t][k]=0u;
}
"""+a)
    s=once(s,"    bb_chop_current[t].age = 0u;\n    bb_chop_current[t].active = 1u;",
        """    bb_chop_current[t].age = 0u;
    bb_chop_current[t].start_frame=start;
    bb_chop_current[t].mode=bb203_modes[t][chop];
    bb_chop_current[t].key=(uint8_t)chop;
    bb_chop_current[t].owner=BB203_LIVE;
    bb_chop_current[t].active = 1u;""")
    # Reverse uses monotonic virtual phase; no negative Q16 or unsigned underflow.
    s=once(s,"""    s0 = (int32_t)bb420_sample_at(track, idx);
    s1 = (int32_t)bb420_sample_at(track, idx + 1u);""",
        """    if(v->mode&BB203_REV){
        if(idx<v->start_frame || end_frame<=v->start_frame){
            v->active=0u;return 0;
        }
        uint32_t rev=end_frame-1u-(idx-v->start_frame);
        s0=(int32_t)bb420_sample_at(track,rev);
        s1=(int32_t)bb420_sample_at(track,rev-1u);
    }else{
        s0 = (int32_t)bb420_sample_at(track, idx);
        s1 = (int32_t)bb420_sample_at(track, idx + 1u);
    }""")
    s=once(s,"void bb430_seq_trigger_sampler(uint32_t track,uint32_t chop,uint32_t velocity)",
        "void bb430_seq_trigger_sampler(uint32_t track,uint32_t chop,uint32_t velocity,uint32_t live,uint32_t off)")
    s=once(s,"    bb_chop_current[track].age=0u;\n    bb_chop_current[track].active=1u;",
        """    bb_chop_current[track].age=0u;
    bb_chop_current[track].start_frame=start;
    bb_chop_current[track].mode=bb203_modes[track][chop];
    bb_chop_current[track].key=(uint8_t)chop;
    bb_chop_current[track].owner=live?BB203_LIVE:BB203_SEQ;
    bb203_off[track]=off;
    bb_chop_current[track].active=1u;""")
    s=once(s,"bb430_seq_trigger_sampler(track,(uint32_t)ev,(uint32_t)bb440_seq_velocity[track][step]);",
        "bb430_seq_trigger_sampler(track,(uint32_t)ev,(uint32_t)bb440_seq_velocity[track][step],0u,abs_tick+bb440_grid_ticks(bb440_seq_grid[track]));")
    s=once(s,"bb430_seq_trigger_sampler((uint32_t)bb430_seq_track,k,127u);",
        "bb430_seq_trigger_sampler((uint32_t)bb430_seq_track,k,127u,1u,0u);")
    s=once(s,"    bb48_tick_noteoffs(tick);","    bb203_seq_off(tick,0u);\n    bb48_tick_noteoffs(tick);")
    s=once(s,"    bb65_stop_transport();\n    bb430_seq_noteoff_fm();","    bb203_seq_off(0u,1u);\n    bb65_stop_transport();\n    bb430_seq_noteoff_fm();")
    s=once(s,"static void bb430_route_keys(uint32_t notes)\n{",
        """static void bb430_route_keys(uint32_t notes)
{
    uint32_t live_sampler=(bb430_page==BB430_PAGE_SAMPLER && bb40_edit_stage==BB40_STAGE_CHOP && !bb40_manual_armed) ||
        (bb430_page==BB430_PAGE_SEQ && bb430_seq_return_page==BB430_PAGE_SAMPLER);
    bb203_release_live(live_sampler?bb410_active_track:BB410_TRACKS,notes);
    if(bb430_page!=BB430_PAGE_DRUM)bb203_drum_pending=0u;""")
    s=once(s,"static void bb430_silence_input_edges(uint32_t notes)\n{",
        "static void bb430_silence_input_edges(uint32_t notes)\n{\n    bb203_release_live(BB410_TRACKS,0u);")
    s=once(s,"    bb410_save_working((uint32_t)bb410_active_track);\n    bb410_active_track=(uint8_t)t;",
        "    bb203_release_live(BB410_TRACKS,0u);\n    bb410_save_working((uint32_t)bb410_active_track);\n    bb410_active_track=(uint8_t)t;")
    # New equal/manual topology starts clean; split/merge follows retained slice.
    s=once(s,"    if (bb40_chop_mode != BB40_MODE_MAN) bb40_apply_chop_mode();",
        """    if (bb40_chop_mode != BB40_MODE_MAN) {
        for(uint32_t k=0u;k<BB_CHOP_COUNT;k++)bb203_modes[bb410_active_track][k]=0u;
        bb40_apply_chop_mode();
    }""")
    s=once(s,"        bb40_manual_started=1u;\n        bb40_manual_next=1u;",
        "        for(uint32_t k=0u;k<BB_CHOP_COUNT;k++)bb203_modes[bb410_active_track][k]=0u;\n        bb40_manual_started=1u;\n        bb40_manual_next=1u;")
    s=once(s,"        bb40_slice_gain_q15[i]=bb40_slice_gain_q15[i-1u];",
        "        bb40_slice_gain_q15[i]=bb40_slice_gain_q15[i-1u];\n        bb203_modes[bb410_active_track][i]=bb203_modes[bb410_active_track][i-1u];")
    s=once(s,"    bb40_slice_gain_q15[s+1u]=bb40_slice_gain_q15[s];",
        "    bb40_slice_gain_q15[s+1u]=bb40_slice_gain_q15[s];\n    bb203_modes[bb410_active_track][s+1u]=bb203_modes[bb410_active_track][s];")
    s=once(s,"        bb40_slice_gain_q15[i]=bb40_slice_gain_q15[i+1u];",
        "        bb40_slice_gain_q15[i]=bb40_slice_gain_q15[i+1u];\n        bb203_modes[bb410_active_track][i]=bb203_modes[bb410_active_track][i+1u];")
    s=once(s,"    bb40_active_slices--;\n    if(bb40_chop_mode",
        "    bb40_active_slices--;\n    bb203_modes[bb410_active_track][bb40_active_slices]=0u;\n    if(bb40_chop_mode")
    # Existing successful snapshot load invokes working-track load exactly once.
    # Clear session-only flags only there, not on ordinary track selection.
    s=once(s,'#include "beta191_bb71_stage_d_fx.c"',
        """static void bb203_restore_working(uint32_t t)
{
    bb203_clear_modes();bb_chop_stop();bb410_load_working(t);
}
#define bb410_load_working bb203_restore_working
#include "beta191_bb71_stage_d_fx.c"
#undef bb410_load_working""")
    # Preserve the active sequenced Bass voice on HOME, including long gates.
    s=once(s,"static void bb65_stop_note(void);","static void bb65_stop_note(void);\nstatic void bb65_note_on(uint32_t physical);")
    s=once(s,"    bb684_perf_open=0u;bb65_stop_note();bb65_held=0u;bb65_prev_held=notes;",
        """    bb684_perf_open=0u;bb65_held=0u;bb65_prev_held=notes;
    if(bb430_seq_running && bb65_seq_note!=BB65_NONE){
        if(bb65_active_note!=bb65_seq_note)bb65_note_on(bb65_seq_note);
    }else bb65_stop_note();""")
    # Pad labels are indexed by internal voice; inverse physical map is exact.
    s=once(s,'{"RIM","SHAKER","CONGA","OHH","CHH","CLAP","SNARE","KICK","K SUB","S THICK","CHH LOFI","BONGO","CRASH","RIDE","TRI","THUMBS"}',
        '{"PAD 08","PAD 07","PAD 05","PAD 04","PAD 03","PAD 06","PAD 02","PAD 01","PAD 09","PAD 10","PAD 11","PAD 12","PAD 13","PAD 14","PAD 15","PAD 16"}')
    # Add explicit drum OCT+ on solitary release; cancel recovery chord.
    s=once(s,"    if (bb430_page!=BB430_PAGE_SAMPLER) return;\n    /* Sampler only.",
        """    if(bb430_page==BB430_PAGE_DRUM){
        const uint32_t up=1u<<FM1_BTN_OCT_UP,down=1u<<BB40_BTN_OCT_DOWN;
        uint32_t held=fm1_in.buttons;
        fm1_in.pressed&=~(up|down);fm1_in.released&=~(up|down);
        if((held&down)||(p&down))bb203_drum_pending=0u;
        else if(p&up)bb203_drum_pending=1u;
        if(r&up){
            if(bb203_drum_pending && bb52_selected_pad<BB52_PADS){
                bb52_mute[bb52_selected_pad]^=1u;bb430_mark_page();
            }
            bb203_drum_pending=0u;
        }
        return;
    }
    if (bb430_page!=BB430_PAGE_SAMPLER) return;
    if(bb40_edit_stage==BB40_STAGE_CHOP && !bb40_manual_armed && bb40_selected_slice<bb40_active_slices){
        uint8_t *mode=&bb203_modes[bb410_active_track][bb40_selected_slice];
        if(p&(1u<<BB440_BTN_ARP)){
            fm1_in.pressed&=~(1u<<BB440_BTN_ARP);fm1_in.released&=~(1u<<BB440_BTN_ARP);
            *mode^=BB203_REV;bb693_dirty(0u);
        }
        if(p&(1u<<BB430_BTN_SEL)){*mode^=BB203_GATE;bb693_dirty(0u);}
    }
    /* Sampler only.""")
    # Actual visible controls; keep the original waveform and edit knobs.
    s=once(s,'    if (bb410_active_track==0u) bb903_text(px,sy,8,30,"DRUMS",0x6DFFu,1);\n    else if (bb410_active_track==1u) bb903_text(px,sy,8,30,"GUITAR",0x6DFFu,1);\n    else bb903_text(px,sy,8,30,"BASS",0x6DFFu,1);',
        """    if(bb40_edit_stage==BB40_STAGE_CHOP && ss<bb40_active_slices){
        uint8_t mode=bb203_modes[bb410_active_track][ss];
        bb903_text(px,sy,8,30,mode&BB203_REV?"REV":"FWD",0x67F6u,1);
        bb903_text(px,sy,52,30,mode&BB203_GATE?"GATE":"1SHOT",0xFE48u,1);
        bb903_text(px,sy,111,30,"ARP DIR SEL MODE",0xF77Bu,1);
    }else bb903_text(px,sy,8,30,"TRIM / AUDITION",0x6DFFu,1);""")
    # Header must refresh when selecting a slice or changing mode.
    s=once(s,"else bb40_cursor_dirty=1u;\n            bb903_not_before",
        "else bb40_cursor_dirty=1u;\n            bb40_ui_dirty=1u;\n            bb903_not_before")
    s=once(s,"*mode^=BB203_REV;bb693_dirty(0u);","*mode^=BB203_REV;bb40_ui_dirty=1u;")
    s=once(s,"*mode^=BB203_GATE;bb693_dirty(0u);","*mode^=BB203_GATE;bb40_ui_dirty=1u;")
    s=once(s,'bb903_text(px,sy,126,202,"REC MAN",0x94B5u,1);',
        'bb903_text(px,sy,126,202,"REC MAN",0x94B5u,1);')
    # Black canvas, contrast, preserve 4x4 pad geometry and redraw paths.
    s=once(s,"bb430_home_sel==i?accent[i]:BB199_VIOLET","bb430_home_sel==i?accent[i]:0x18C3u")
    s=once(s,"uint16_t bg=bb52_mute[p]?0x7800u:(p==bb52_selected_pad?0xFE48u:0x3990u);",
        "uint16_t bg=bb52_mute[p]?0x3000u:(p==bb52_selected_pad?0xFE48u:0x0000u);")
    s=once(s,"        bb903_rect(px,sy,x,y,52,33,bg);",
        """        bb903_rect(px,sy,x,y,52,33,bg);
        uint16_t edge=bb52_mute[p]?BB_RED:0xFE48u;
        bb903_rect(px,sy,x,y,52,1,edge);bb903_rect(px,sy,x,y+32,52,1,edge);
        bb903_rect(px,sy,x,y,1,33,edge);bb903_rect(px,sy,x+51,y,1,33,edge);""")
    s=once(s,'"SEQ  INDIVIDUAL DRUM LANES"','"OCT+ MUTE LANE  SEQ EDIT"')
    # Distinct full cell, hit, edit outline and playhead; same 20px bounds/masks.
    anchor="static void bb52_render(uint16_t *px,uint32_t sy)"
    s=once(s,anchor,"""static void bb203_step_cell(uint16_t *px,uint32_t sy,uint32_t x,uint32_t y,
    uint32_t enabled,uint32_t hit,uint32_t play,uint32_t edit,uint32_t beat,uint16_t colour)
{
    if(!enabled){bb903_rect(px,sy,x,y,11,16,0x0841u);return;}
    bb903_rect(px,sy,x,y,12,16,hit?colour:0x2104u);
    if(edit){
        bb903_rect(px,sy,x,y,12,1,0x6DFFu);bb903_rect(px,sy,x,y+15u,12,1,0x6DFFu);
        bb903_rect(px,sy,x,y,1,16,0x6DFFu);bb903_rect(px,sy,x+11u,y,1,16,0x6DFFu);
    }
    if(play)bb903_rect(px,sy,x+2u,y+2u,8,3,0xF9CAu);
    if(beat)bb903_rect(px,sy,x,y+17u,12,2,colour);
}
"""+anchor)
    a=s.index("            if(step>=len){bb903_rect(px,sy,x,y,11,16,0x294Bu);continue;}")
    b=s.index("\n        }\n        }",a)
    s=s[:a]+"""            bb203_step_cell(px,sy,x,y,step<len,hit,bb430_seq_running && step==play,
                step==edit,(c&3u)==0u,0xFE48u);"""+s[b:]
    a=s.index("        if (s>=(uint32_t)bb440_seq_length[t]) { bb903_rect")
    b=s.index("\n        }\n    }",a)
    s=s[:a]+"""        bb203_step_cell(px,sy,x,y,s<(uint32_t)bb440_seq_length[t],bb440_event_active(t,s),
            s==(uint32_t)bb430_seq_step && bb430_seq_running,s==edit,(c&3u)==0u,
            t==BB430_TRACK_FM?0xFC1Fu:0x67F6u);
        if(s<(uint32_t)bb440_seq_length[t] && t==BB430_TRACK_FM && bb73_fm_cells[s])
            bb903_rect(px,sy,x+3u,y+6u,5u,5u,0xFBC6u);"""+s[b:]
    a=s.index("        if(s>=(uint32_t)bb65_length){bb903_rect")
    b=s.index("\n        }\n    }",a)
    s=s[:a]+"""        bb203_step_cell(px,sy,x,y,s<(uint32_t)bb65_length,bb65_pattern[s]<27u,
            playing && s==play,s==bb65_edit_step,(c&3u)==0u,0x6DFFu);
        if(s<(uint32_t)bb65_length && arp_cells[s])bb903_rect(px,sy,x+3u,y+6u,5u,5u,0xFBC6u);
        if(s<(uint32_t)bb65_length && (bb66_step_tick(s)%384u)==0u)
            bb903_rect(px,sy,x,y+17u,11,3,0x6DFFu);"""+s[b:]
    # Preserve control ownership; signal new actions on the normal LED path.
    s=once(s,"(bb430_page==BB65_PAGE_BASS_SEQ && !bb65_seq_enabled));",
        "(bb430_page==BB65_PAGE_BASS_SEQ && !bb65_seq_enabled) ||\n        (bb430_page==BB430_PAGE_DRUM && bb52_mute[bb52_selected_pad]));")
    s=once(s,"(bb430_page==BB65_PAGE_BASS && bb684_perf_open));",
        "(bb430_page==BB65_PAGE_BASS && bb684_perf_open) ||\n        (bb430_page==BB430_PAGE_SAMPLER && bb40_edit_stage==BB40_STAGE_CHOP && bb40_selected_slice<bb40_active_slices && (bb203_modes[bb410_active_track][bb40_selected_slice]&BB203_REV)));")
    s=once(s,"(bb430_page==BB65_PAGE_BASS_SEQ && (bb66_tools_open || bb66_sel_tracking || bb66_undo_good)));",
        "(bb430_page==BB65_PAGE_BASS_SEQ && (bb66_tools_open || bb66_sel_tracking || bb66_undo_good)) ||\n        (bb430_page==BB430_PAGE_SAMPLER && bb40_edit_stage==BB40_STAGE_CHOP && bb40_selected_slice<bb40_active_slices && (bb203_modes[bb410_active_track][bb40_selected_slice]&BB203_GATE)));")
    s=once(s,"(1u<<BB430_BTN_REC)|(1u<<BB440_BTN_GLO); break;",
        "(1u<<BB430_BTN_REC)|(1u<<BB440_BTN_GLO)|\n                       (bb40_edit_stage==BB40_STAGE_CHOP?((1u<<BB430_BTN_SEL)|(1u<<BB440_BTN_ARP)):0u); break;")
    s=once(s,"            default:\n                avail|=(1u<<BB430_BTN_SEQ); break;",
        "            case BB430_PAGE_DRUM:\n                avail|=(1u<<BB430_BTN_SEQ)|(1u<<FM1_BTN_OCT_UP); break;\n            default:\n                avail|=(1u<<BB430_BTN_SEQ); break;")
    return s

B201_SHA="9378bbda750ada189b1ff60d9d63b01266c6cde42dbc536d52da3fbefe724b6e"
B201_ZIP_SHA="b174fe9c1ba697c37dee2511c10ed01ee7ad1533fe65a0d22f7140d7836578e4"
def verified_b201():
    import beta201_fm827_ui_review as b201
    name="Beta201_FM827_UI_Native_REVIEW_ONLY_DO_NOT_FLASH.zip"
    paths=sorted(b201.DEST.glob("source-*/"+name))+[Path.home()/"Downloads"/name]
    for path in paths:
        if path.is_file() and not path.is_symlink() and sha(path.read_bytes())==B201_ZIP_SHA:
            with zipfile.ZipFile(path) as z:
                need(sha(z.read(b201.SOURCE))==B201_SHA,"B201 source hash")
                need(sha(z.read(b201.AUDIO))=="0cf8425fee30e85e7770cfff2561be4bd74d86b46d5f33f24ecca732300cf946","B201 audio hash")
                need(sha(z.read(b201.UI))=="2b88c81a217226dfc2d7196033e6249ccb78cffb4b470f959e6d601f51973bff","B201 UI hash")
                return z.read(b201.SOURCE).decode()
    raise RuntimeError("STOP B203: exact B201 review ZIP missing")
def transform(s):
    import beta201_fm827_ui_review as b201
    parent=b201.transform(s)
    need(sha(parent.encode())==B201_SHA and parent==verified_b201(),"not exact B201 generated source")
    return refine(parent)
def build(native,link):
    import beta198_fm825_packed_drum_package as parent
    import beta136_fm816_mpc_review as util
    parent.native(native)
    import beta200_fm826_ui_package as b200
    b200.native(b200.find_native(),native)
    with zipfile.ZipFile(native) as z:
        raw=z.read("B197_PACKED_DRUM_REVIEW_ONLY_DO_NOT_FLASH.c")
        need(sha(raw)==PARENT_SHA,"parent C hash")
        for name in parent.PIN:
            if name.endswith((".inc",".h")):
                need(sha((PROJECT/name).read_bytes())==parent.PIN[name],"linked include differs: "+name)
    source=transform(raw.decode("utf-8")).encode()
    additions={n:(PROJECT/n).read_bytes() for n in (AUDIO,UI)}
    out=DEST/("source-"+sha(source+b"".join(additions.values())))
    need(not DEST.is_symlink() and not out.is_symlink(),"unsafe output")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SOURCE;util.safe_write(src,source)
    for n,v in additions.items():util.safe_write(out/n,v)
    report={"parent_source_sha256":PARENT_SHA,"source_sha256":sha(source),
            "includes":{n:sha(v) for n,v in additions.items()},
            "status":"SOURCE ONLY — DO NOT FLASH","flash_approved":False,"device_access":False,
            "splash_target_ms":3000,"lcd_buffer_bytes":15360,"fwsc_generated":False}
    files=[src,out/AUDIO,out/UI]
    if link:
        import beta126_fm816_drum_writer as origin
        import beta197_packed_drum_native_review as b197
        import beta191_fm822_project_fx_repair as fx
        import stagebk9_factory_free as linker
        import build_beta01 as compiler
        from beta135_fm816_linked_symbols import parse_sections,parse_symbols
        b197.configure();b170=b197.b170
        reconstructed=b170.candidate_source(b170.parent_source())
        b170.included_core_guards()
        need(sha(reconstructed.encode())==PARENT_SHA,"reconstructed parent differs")
        pinned,_=b170.b164.b162.parent.b147.verified_parent()[:2]
        need(origin.previous.stage_fm812_validator(ROOT,out,source.decode())==pinned["DX7_Bass_validator_sha256"],"vendor validator mismatch")
        util.safe_write(out/fx.MODULE,fx.module().encode())
        linked={};linker.actual_link(ROOT,out,src,linked)
        app=out/"StageBK9_FM808_APP_LINK_ONLY.bin";elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=compiler.tc("common/bin/objdump","-h",elf)
        symbols=compiler.tc("common/bin/objdump","-t",elf)
        disasm=compiler.tc("common/bin/objdump","-d","-j",".ram_text",elf)
        sym={x["symbol"]:x for x in parse_symbols(symbols)}
        sec=parse_sections(sections);binary=app.read_bytes()
        free=linked["ram_remaining"];gap=0x5a000-0x4120-len(binary)
        guards=(free>=3072 and gap>=4096 and sec[".ram_text"]["bytes"]==10588 and
                all(sym.get(n,{}).get("section")==".ram_text" for n in ("bb145_timer5_irq","fm1_input_tick")) and
                all(sym.get(n,{}).get("section")==".text" for n in ("bb_fm_render","b197_usb_service","b195_usb_service","b126_usb_service","b187_checksum_usb_review","bb72_sync_service")) and
                all(sym.get(n,{}).get("bytes")==v for n,v in (("bb903_strip",15360),("sx_out_q",256),("bb71d_mix",78),("bb164_velocity_full_q15",64))) and
                binary.count(b"B199 DROP TITLE UI")==1 and binary.count(b"B201 BELL AND COLOUR UI")==1 and binary.count(b"B203 REVERSE GATE BLACK UI")==1 and binary.count(b"FM-1_994")==2 and
                all(binary.count(m)==1 for m in (b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")))
        report.update(status="NATIVE LINK REVIEW — DO NOT FLASH" if guards else "NATIVE GUARD STOP — DO NOT FLASH",
            native_app_bytes=len(binary),native_app_sha256=sha(binary),native_elf_sha256=sha(elf.read_bytes()),
            free_static_ram_bytes=free,gap_to_BBD1_bytes=gap,fast_sram_bytes=sec[".ram_text"]["bytes"],
            guards_pass=guards,delta_app_bytes=len(binary)-168400,delta_free_ram=free-10448)
        files += [app,elf,out/fx.MODULE]
        for name,body in (("sections.txt",sections),("symbols.txt",symbols),("ram_disassembly.txt",disasm)):
            util.safe_write(out/name,body.encode());files.append(out/name)
    receipt=out/("B203_Native_Review.json" if link else "B203_Source_Review.json")
    util.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode());files.append(receipt)
    target=out/("Beta203_FM828_CREATIVE_Native_REVIEW_ONLY_DO_NOT_FLASH.zip" if link else "Beta203_FM828_CREATIVE_Source_REVIEW_ONLY_DO_NOT_FLASH.zip")
    if not target.exists():
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
            for p in files:z.writestr(p.name,p.read_bytes())
        util.safe_write(target,buf.getvalue())
    with zipfile.ZipFile(target) as z:need(set(z.namelist())=={p.name for p in files} and all(z.read(p.name)==p.read_bytes() for p in files),"review ZIP mismatch")
    print(json.dumps(report,indent=2));print("UPLOAD:",target);print("NO FWSC / NO DEVICE ACCESS / DO NOT FLASH")
    return 0 if not link or report["guards_pass"] else 1
def main():
    import beta198_fm825_packed_drum_package as parent
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--source-only",action="store_true");g.add_argument("--link-review",action="store_true")
    p.add_argument("--native",type=Path,default=parent.NATIVE);a=p.parse_args()
    try:return build(a.native,a.link_review)
    except Exception as e:print("STOP:",e,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
