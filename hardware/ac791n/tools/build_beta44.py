#!/usr/bin/env python3
'''Build FM-1 B-Boy Hardware Beta 4.4 / FM-1_940 — desktop SEQ parity pass.'''
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

THIS = Path(__file__).resolve()
ROOT = THIS.parents[3]
HW = ROOT / "hardware" / "ac791n"
TOOLS = HW / "tools"
B432_PATH = TOOLS / "build_beta432.py"
FRAG = TOOLS / "beta44"
PRODUCT = "FM-1_940"
MIN_FREE_APP = 8192


def read_frag(name: str) -> str:
    p = FRAG / name
    if not p.is_file():
        raise SystemExit(f"STOP: Beta 4.4 fragment missing: {p}")
    return p.read_text().strip()


def load_beta432_seed():
    if not B432_PATH.is_file():
        raise SystemExit("STOP: hardware/ac791n/tools/build_beta432.py is required")
    src = B432_PATH.read_text()
    # Promote the inherited 4.3.2 identity BEFORE executing its builder chain.
    # This matters because the deepest build_app() link gate is inherited from
    # that chain and validates the product marker itself.  Promoting only the
    # final generated C leaves that earlier gate expecting FM-1_932.
    src = src.replace("FM-1_932", PRODUCT)
    src = src.replace("BBOY STARTUP 932", "BBOY STARTUP 940")
    ns = {"__name__": "build_beta432_seed_for_beta44", "__file__": str(B432_PATH), "__package__": None}
    exec(compile(src, str(B432_PATH), "exec"), ns)
    needed = ("SEED","DXBANK","DRUM","base","BUILD","GEN","SOURCE_BANK","B42_VALIDATE",
              "materialise_beta43","validate_beta43_retained_payloads","validate_beta43_final_drum_source",
              "_bb430_const_array_block")
    missing = [n for n in needed if n not in ns]
    if missing:
        raise SystemExit("STOP: Beta 4.3.2 seed missing: " + ", ".join(missing))
    return ns


B432 = load_beta432_seed()
SEED = B432["SEED"]
DXBANK = B432["DXBANK"]
DRUM = B432["DRUM"]
base = B432["base"]
BUILD = B432["BUILD"]
GEN = B432["GEN"]
SOURCE_BANK = B432["SOURCE_BANK"]
B42_VALIDATE = B432["B42_VALIDATE"]
B432_ARRAY_BLOCK = B432["_bb430_const_array_block"]
B432_FINAL_DRUM = B432["validate_beta43_final_drum_source"]
ORIG_MATERIALISE = B432["materialise_beta43"]


def replace_once(src: str, old: str, new: str, why: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"STOP: Beta 4.4 {why} anchor count {n}, expected 1")
    return src.replace(old, new, 1)


def _find_matching_brace(src: str, open_pos: int) -> int:
    depth = 0
    i = open_pos
    state = "code"
    quote = ""
    while i < len(src):
        ch = src[i]
        nxt = src[i+1] if i+1 < len(src) else ""
        if state == "code":
            if ch == "/" and nxt == "/": state = "line"; i += 2; continue
            if ch == "/" and nxt == "*": state = "block"; i += 2; continue
            if ch in ("'", '"'): state = "string"; quote = ch; i += 1; continue
            if ch == "{": depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0: return i
            i += 1
        elif state == "line":
            if ch == "\n": state = "code"
            i += 1
        elif state == "block":
            if ch == "*" and nxt == "/": state = "code"; i += 2
            else: i += 1
        else:
            if ch == "\\": i += 2
            elif ch == quote: state = "code"; i += 1
            else: i += 1
    raise SystemExit("STOP: Beta 4.4 C function brace scan ran off end of source")


def replace_c_function(src: str, signature: str, replacement: str, why: str) -> str:
    n = src.count(signature)
    if n != 1:
        raise SystemExit(f"STOP: Beta 4.4 {why} signature count {n}, expected 1")
    start = src.index(signature)
    op = src.index("{", start + len(signature))
    end = _find_matching_brace(src, op) + 1
    return src[:start] + replacement.rstrip() + src[end:]


def patch_beta44_source(main: str) -> str:
    # The 4.3.2 builder chain is identity-promoted when loaded, so the inherited
    # generated source must already be a 940 source before feature patching.
    if '"BBOY STARTUP 940"' not in main or "FM-1_940" not in main:
        raise SystemExit("STOP: Beta 4.4 inherited seed identity was not promoted before materialisation")
    if "FM-1_932" in main or "BBOY STARTUP 932" in main:
        raise SystemExit("STOP: Beta 4.4 inherited seed still contains stale 932 identity")
    main = replace_once(main, '"FIXED 1/16 FIRST PASS"', '"VARIABLE GRID DESKTOP PASS"', "grid identity")

    # The click mixer is called from the existing audio path, which appears
    # before the strip/UI block where the 4.4 globals are inserted.
    audio_decl = "static void bb_audio_service(void);"
    main = replace_once(main, audio_decl, audio_decl + "\nstatic int32_t bb440_click_mix_one(int32_t input);",
                        "early click-mix declaration")

    anchor = "static uint16_t bb431_seq_dirty_mask;"
    main = replace_once(main, anchor, anchor + "\n" + read_frag("globals.inc"), "SEQ parity globals")

    if main.count("bb_sample_mix_one(s);") != 1:
        raise SystemExit(f"STOP: Beta 4.4 sample-mix hook count {main.count('bb_sample_mix_one(s);')}, expected 1")
    main = main.replace("bb_sample_mix_one(s);", "bb_sample_mix_one(s);\n        s = bb440_click_mix_one(s);", 1)

    start_sig = "static uint32_t bb430_step_period_ticks(void)"
    end_sig = "static __attribute__((noinline,used)) void bb430_drum_keys(uint32_t notes)"
    if main.count(start_sig) != 1 or main.count(end_sig) != 1:
        raise SystemExit("STOP: Beta 4.4 sequencer-core span anchors missing")
    a = main.index(start_sig)
    b = main.index(end_sig, a)
    main = main[:a] + read_frag("core.inc") + "\n\n" + main[b:]

    main = replace_c_function(main, "static void bb430_init(void)", read_frag("init.inc"), "initialisation")
    main = replace_c_function(main, "static void bb430_seq_controls(uint32_t notes)", read_frag("controls.inc"), "SEQ controls")
    main = replace_c_function(main, "static __attribute__((noinline,used)) void bb431_edit_current(uint32_t notes)",
                              read_frag("edit.inc"), "context EDIT")
    main = replace_c_function(main, "static void bb430_handle_buttons(uint32_t notes)", read_frag("buttons.inc"), "SEQ button map")
    main = replace_c_function(main, "static void bb430_render_seq(uint16_t *px,uint32_t sy)", read_frag("render.inc"), "SEQ renderer")
    main = replace_c_function(main, "static void bb430_set_leds(void)", read_frag("leds.inc"), "SEQ LEDs")

    sig = "static void bb430_open_seq(uint32_t notes)"
    if main.count(sig) != 1:
        raise SystemExit("STOP: Beta 4.4 open-SEQ function missing")
    st = main.index(sig); op = main.index("{", st); en = _find_matching_brace(main, op)+1
    block = main[st:en]
    block = replace_once(block,
        "    if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_MIXER) return;",
        "    uint8_t old_track=bb430_seq_track;\n    if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_MIXER) return;",
        "open-SEQ old track")
    block = replace_once(block,
        "    bb430_silence_input_edges(notes);\n    bb430_mark_page();",
        "    bb440_tools_open=0u; bb440_fm_note_edit=0u;\n"
        "    if (!bb430_seq_running && old_track!=bb430_seq_track) { bb440_rec_mode=BB440_REC_OFF; bb430_seq_record=0u; }\n"
        "    bb430_silence_input_edges(notes);\n    bb430_mark_page();",
        "open-SEQ cleanup")
    main = main[:st] + block + main[en:]
    return main


def validate_beta44_source(src: str) -> None:
    required = [
        '"SEQ DESKTOP PARITY 940"','"96 PPQN TRANSPORT"','"GRID 1/8 1/16 1/32 1/8T 1/16T"',
        '"REC OVR WAIT"','"FREE CURR QNTZ"','"CLICK COUNTIN UNDO"','"APPLY QUANTISE FX"',
        '"SEQ TOOLS HALF DOUBLE"','"DR MULTIHIT STEP MASK"','"FM SEQ NOTE GATE EDIT"',
        "#define BB440_BTN_GLO 7u","#define BB440_BTN_ARP 10u",
        "static const uint8_t v[BB440_GRID_COUNT]={48u,24u,12u,32u,16u};",
        "us=60000000u/((uint32_t)bb430_bpm*96u);",
        "bb440_rec_mode=(uint8_t)((bb440_rec_mode+1u)&3u);",
        "bb440_countin_bars=(uint8_t)((bb440_countin_bars+1u)%3u);",
        "bb440_rec_timing=(uint8_t)((bb440_rec_timing+1u)%3u);",
        "bb440_click_on^=1u;","bb440_seq_mute[t]^=1u;","bb440_quantize_current();","bb440_undo();",
        "BB440_HOLD_MS*1000u*FM1_TICKS_PER_US",
        "bb430_seq_event[track][step]|=(uint8_t)(1u<<event);",
        "bb440_tools_open^=1u;","bb440_half_double((uint32_t)bb440_tool);","bb440_fm_note_edit^=1u;",
        "s = bb440_click_mix_one(s);","fm1_in.released&=~owned;",
        "bb430_seq_trigger_sampler((uint32_t)bb430_seq_track,k,127u);","bb440_handle_key_event(pad);",
        "bb440_armed_track=bb430_seq_track;",
        "track=bb440_armed_track<BB430_SEQ_TRACKS?(uint32_t)bb440_armed_track:(uint32_t)bb430_seq_track;",
        "oldtrack!=(uint32_t)bb430_seq_track && !bb430_seq_running && !bb440_countin_active",
    ]
    missing = [x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 4.4 source gates missing: {missing}")
    forbidden = ['"FIXED 1/16 FIRST PASS"','"BBOY STARTUP 932"','FM-1_932',
                 "static uint32_t bb430_step_period_ticks(void)","bb430_seq_record^=1u;"]
    stale = [x for x in forbidden if x in src]
    if stale:
        raise SystemExit(f"STOP: Beta 4.4 stale fixed-sequencer architecture remains: {stale}")

    a = src.index("static void normal_loop(void)")
    b = src.index("\nvoid fm1_cstart(void)", a)
    normal_src = src[a:b]
    bad = [x for x in ("lcd_fill(","lcd_sync(","draw_text(","show_normal(","show_live(") if x in normal_src]
    if bad:
        raise SystemExit(f"STOP: Beta 4.4 normal_loop contains direct LCD work: {bad}")
    if "bb903_ui_service(notes);" not in normal_src or "bb430_seq_service(now);" not in normal_src:
        raise SystemExit("STOP: Beta 4.4 live strip/transport services missing from normal_loop")

    btn = re.search(r"static void bb430_handle_buttons\(uint32_t notes\)\n\{(.*?)\n\}", src, re.S)
    if not btn:
        raise SystemExit("STOP: Beta 4.4 button router missing")
    for need in ("BB440_BTN_ARP","bb440_toggle_click()","BB440_BTN_GLO","bb440_cycle_countin()",
                 "BB40_BTN_OCT_DOWN","bb440_cycle_timing()","FM1_BTN_OCT_UP","bb440_toggle_mute()",
                 "BB430_BTN_FX","bb440_quantize_current()","BB430_BTN_REC","bb440_cycle_rec_mode()"):
        if need not in btn.group(1):
            raise SystemExit(f"STOP: Beta 4.4 desktop SEQ button mapping missing: {need}")

    ctl = re.search(r"static void bb430_seq_controls\(uint32_t notes\)\n\{(.*?)\n\}", src, re.S)
    if not ctl:
        raise SystemExit("STOP: Beta 4.4 SEQ encoder router missing")
    for need in ("BB40_ENC_SELECT","BB40_ENC_PRESETS","BB40_ENC_ALGORITHM","BB40_ENC_K1","BB40_ENC_K2",
                 "BB40_ENC_K3","BB40_ENC_K4","bb440_click_div","bb440_seq_grid","bb440_seq_swing",
                 "bb440_seq_length","bb440_seq_edit_step","bb430_bpm","bb440_entry_velocity"):
        if need not in ctl.group(1):
            raise SystemExit(f"STOP: Beta 4.4 desktop SEQ knob mapping missing: {need}")



def validate_beta44_retained_payloads(before: str, after: str, drums: list[dict]) -> None:
    frozen = [
        "BB420_ULAW_DECODE",
        "BB420_SOURCE_A", "BB420_SOURCE_B", "BB420_SOURCE_C",
        "BB_DX7_PITCH_TEST_VOICE", "BB_DX7_FM_STACK_VOICE",
        "BB_DX7_FEEDBACK_VOICE", "BB_DX7_FIXED316_VOICE",
        "BB_DX7_MULTI_ALG5_VOICE",
    ]
    frozen += [DRUM["c_symbol"](item["label"]) for item in drums]
    changed = [sym for sym in frozen if B432_ARRAY_BLOCK(before, sym) != B432_ARRAY_BLOCK(after, sym)]
    if changed:
        raise SystemExit(f"STOP: Beta 4.4 changed inherited audio payload array(s): {changed}")

    route = re.search(r"static void bb430_route_keys\(uint32_t notes\)\n\{(.*?)\n\}", after, re.S)
    if not route:
        raise SystemExit("STOP: Beta 4.4 page-aware live key router missing")
    for need in ("bb430_page==BB430_PAGE_SYNTH","bb_fm_from_keys(notes);",
                 "bb430_page==BB430_PAGE_DRUM","bb430_drum_keys(notes);",
                 "bb40_edit_mode=1u;","bb40_chop_keys(notes&BB_CHOP_KEY_MASK);"):
        if need not in route.group(1):
            raise SystemExit(f"STOP: Beta 4.4 live route missing: {need}")

    dispatch = re.search(r"static void bb440_dispatch_event\(uint32_t track,uint32_t step,uint32_t abs_tick\)\n\{(.*?)\n\}", after, re.S)
    if not dispatch:
        raise SystemExit("STOP: Beta 4.4 96-PPQN sequencer dispatch function missing")
    for need in ("bb430_seq_trigger_sampler","BB430_TRACK_FM","bb_fm_note_on",
                 "BB430_TRACK_DR","bb_sample_trigger"):
        if need not in dispatch.group(1):
            raise SystemExit(f"STOP: Beta 4.4 sequencer destination route missing: {need}")

def materialise_beta44():
    hashes = ORIG_MATERIALISE()
    main_path = GEN / "bboy_beta43.c"
    before = main_path.read_text()
    main = patch_beta44_source(before)
    if "FM-1_932" in main or "BBOY STARTUP 932" in main:
        raise SystemExit("STOP: Beta 4.4 source identity promotion incomplete before compile")
    drums = DRUM["read_bank"]()
    validate_beta44_retained_payloads(before, main, drums)
    validate_beta44_source(main)
    main_path.write_text(main)
    hashes["bboy_beta43.c"] = hashlib.sha256(main_path.read_bytes()).hexdigest()
    return hashes


SEED["materialise_beta43"] = materialise_beta44


def write_report(pkgmeta: dict, buildmeta: dict, output: Path, stock: Path) -> None:
    free = pkgmeta["app_slot"] - pkgmeta["app_bytes"]
    lines = [
        "FM-1 B-BOY HARDWARE BETA 4.4 - DESKTOP SEQ PARITY - BUILD REPORT",
        "================================================================",
        "",
        f"Candidate:       {output}",
        f"Package ID:      {pkgmeta['product']}",
        f"Package SHA256:  {pkgmeta['package_sha256']}",
        f"Package bytes:   {pkgmeta['package_bytes']}",
        f"App bytes:       {pkgmeta['app_bytes']} / {pkgmeta['app_slot']} stock slot",
        f"Free app tail:   {free}",
        f"RAM data+bss:    {buildmeta['ram_data_bss']} / {96*1024}",
        f"RAM flash code:  {buildmeta['ram_text']} / {0x6000}",
        f"Entry point:     0x{buildmeta['entry']:08X}",
        f"Stock source:    {stock}",
        f"Stock SHA256:    {pkgmeta['stock_sha256']}",
        f"SLOOP HAL pin:   {buildmeta['sloop_commit']}",
        f"Dexed/msfa ref:  {SEED['DEXED_REF']}",
        "",
        "DESKTOP SEQ CONTROL MAP",
        "-----------------------",
        "SEQ        = enter/leave sequencer for current instrument",
        "PLAY       = global start/stop; starts armed REC/OVR after count-in",
        "REC        = stopped: OFF -> REC -> OVR -> WAIT -> OFF; running: OVR punch in/out",
        "ARP        = click ON/OFF",
        "GLO short  = count-in OFF -> 1 BAR -> 2 BAR",
        "GLO hold   = open/close HALF/DOUBLE tools",
        "SEL short  = clear current edit step; in tools execute HALF/DOUBLE",
        "SEL hold   = undo last destructive sequencer edit",
        "FX         = apply quantise to current sequence lane",
        "OCT-       = live timing FREE -> CURR -> QNTZ",
        "OCT+       = mute/unmute current sequence lane",
        "SELECT     = click subdivision; in tools choose HALF/DOUBLE",
        "PRESETS    = grid 1/8, 1/16, 1/32, 1/8T, 1/16T",
        "ALGORITHM  = swing 50..75%",
        "K1         = sequence length 1..64 steps",
        "K2         = edit step; FM NOTE EDIT selects recorded FM event",
        "K3         = BPM 40..240",
        "K4         = entry velocity 1..127; FM NOTE EDIT changes gate length",
        "EDIT on FM SEQ = STEP EDIT / NOTE EDIT",
        "",
        "RECORD / TIMING",
        "---------------",
        "REC clears the current lane when the take actually starts, then becomes OVR after one loop.",
        "OVR preserves the lane. WAIT starts on the first played event at tick zero with no count-in.",
        "During count-in the keybed auditions only; no events are written.",
        "With record mode OFF and transport stopped, keys perform step entry at the K2 edit cursor.",
        "Global clock = 96 PPQN. Grid ticks: 1/8=48, 1/16=24, 1/32=12, 1/8T=32, 1/16T=16.",
        "Straight grids use 50..75% swing; triplet grids keep the swing value but add no extra delay.",
        "FREE retains raw transport tick until FX/APPLY Q; CURR uses passing step; QNTZ snaps to swung grid.",
        "",
        "CLICK / COUNT-IN / UNDO",
        "-----------------------",
        "Click divisions: 1/4, 1/8, 1/16, 1/8T, 1/16T.",
        "Count-in: OFF / 1 BAR / 2 BAR. Count-in click sounds even when normal click is OFF.",
        "Hold SEL restores the last REC/WAIT clear, OVR punch snapshot, step clear, quantise, HALF or DOUBLE.",
        "",
        "DRUM SEQ",
        "--------",
        "Left 8 keys remain KICK / SNARE / CHH / OHH / CONGA / CLAP / SHAKER / RIM.",
        "DR cells are now 8-bit pad masks, allowing simultaneous drum hits on one step.",
        "",
        "BETA 4.4 TARGET GATES",
        "---------------------",
        "PASS - FM-1_932 all-page live strip UI retained",
        "PASS - FM-1_920 A/B/C source bank retained",
        "PASS - desktop SEQ button and encoder map linked",
        "PASS - 96 PPQN transport + five grids + swing linked",
        "PASS - REC/OVR/WAIT + FREE/CURR/QNTZ linked",
        "PASS - click + count-in + hold-SEL undo linked",
        "PASS - FX apply quantise linked",
        "PASS - HALF/DOUBLE tools linked",
        "PASS - FM note gate edit linked",
        "PASS - DR multi-hit mask linked",
        "PASS - normal_loop contains no direct LCD calls",
        "PASS - 903 nonblocking double-strip UI remains live",
        "",
        "RECOVERY / PACKAGE GATES",
        "------------------------",
        "PASS - target app fits exact stock V15 app.bin slot",
        f"PASS - at least {MIN_FREE_APP} app bytes remain free",
        "PASS - stock V15 app-area geometry retained",
        "PASS - UBOOT/config flash head retained byte-for-byte",
        "PASS - VM/BTIF/USR/key_mac retained byte-for-byte",
        "PASS - official stock V15 ota.bin retained byte-for-byte",
        "PASS - OTA staging restriction retained",
        "PASS - OCT- boot recovery retained",
        "PASS - OCT-/OCT+ 3 s application recovery retained",
        "PASS - mask-ROM UBOOT soft-key ignored",
        "PASS - usb_update_mode absent",
        "PASS - RAM flash-driver section contains no call instructions",
        "",
        "BETA 4.4 HARDWARE TEST",
        "----------------------",
        "1. Confirm 932-level UI responsiveness with a busy five-track sequence.",
        "2. PRESETS cycles all five grids; ALGORITHM adjusts swing 50..75.",
        "3. ARP toggles click; SELECT cycles click division.",
        "4. GLO short cycles count-in. Arm REC and verify count-in before take starts.",
        "5. REC clears once and auto-OVR after loop one; OVR preserves; WAIT starts on first hit.",
        "6. OCT- cycles FREE/CURR/QNTZ. Record late in FREE, press FX and verify snap.",
        "7. K2 chooses edit step; short SEL clears it; hold SEL ~0.55 s restores it.",
        "8. Hold GLO: SELECT HALF/DOUBLE; SEL execute; hold SEL undo.",
        "9. OCT+ mutes/unmutes selected sequence lane.",
        "10. DR: record kick+hat on the same step and verify both play.",
        "11. FM SEQ: EDIT toggles NOTE EDIT; K2 selects event; K4 changes gate.",
        "12. Stress HOME/SEQ/EDIT/PLAY/REC with click and all tracks running.",
        "",
        "KNOWN LIMITS",
        "------------",
        "FM hardware sequencing remains monophonic; poly FM steps are later.",
        "Velocity is stored for every event and scales sampler A/B/C; DR/FM velocity scaling is later.",
        "DR multi-hit events share one timing cell per visible step; independent per-pad FREE microtiming is later.",
        "Sequence persistence is not implemented; power cycle clears patterns.",
        "MIXER remains a navigation foundation.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until .fwsc + Beta44 build report + Beta44 preflight are independently reviewed.",
        "",
    ]
    (BUILD / "Beta44_Build_Report.txt").write_text("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True)
    args = ap.parse_args()
    stock = args.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")
    bank = SOURCE_BANK()

    if base.use_docker():
        chk = subprocess.run(["docker","info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image, buildmeta = SEED["build_app"]()
    src = (GEN / "bboy_beta43.c").read_text()
    DXBANK["validate_bank_source"](src)
    drums = DRUM["read_bank"]()
    B432_FINAL_DRUM(src, drums)
    # The inherited Beta 4.2/4.3.2 validator was identity-promoted to 940 when
    # the seed chain was loaded, so validate the real generated source directly.
    B42_VALIDATE(src, bank)
    validate_beta44_source(src)

    required_markers = [
        b"PATCH BANK 5",b"SAMPLER ALPHA",b"DRUM BANK 8",b"CHOP MODE 24",
        b"SAMPLER EDIT ALPHA",b"STOCK STYLE STRIP UI",b"DOUBLE 240X24 RGB565",
        b"NONBLOCKING LCD DMA",b"DEFERRED STRIP FLUSH",b"BBOY STARTUP 940",
        b"SAMPLER TRACKS A B C",b"DISTINCT SOURCE PER TRACK",b"ABC DISTINCT SOURCE BANK",
        b"14400 ULAW8 MONO",b"A DRUM SF_BEATC90_07",b"B GTR SF_CHOPGTR90C_03",b"C BASS SF_MRONBASS90C_02",
        b"HOME LAUNCHER 4",b"DESKTOP HOME PARITY",b"SEQUENCER CORE 64",b"FIVE TRACK A B C FM DR",
        b"VARIABLE GRID DESKTOP PASS",b"LIVE RECORD CORE",b"GLOBAL TRANSPORT",
        b"DESKTOP BUTTON MAP SEL3 SEQ11",b"DRUM LEFT8",b"SAMPLER WORK PAGE ONLY",b"SEQ FOLLOWS INSTRUMENT",
        b"ALL PAGE LIVE STRIP UI",b"COOPERATIVE LIVE WAVE CACHE",b"DRUM ORDER KICK SNARE CHH OHH CONGA CLAP SHAKER RIM",
        b"SEQ DESKTOP PARITY 940",b"96 PPQN TRANSPORT",b"GRID 1/8 1/16 1/32 1/8T 1/16T",
        b"REC OVR WAIT",b"FREE CURR QNTZ",b"CLICK COUNTIN UNDO",b"APPLY QUANTISE FX",
        b"SEQ TOOLS HALF DOUBLE",b"DR MULTIHIT STEP MASK",b"FM SEQ NOTE GATE EDIT",
    ]
    missing = [m.decode("ascii") for m in required_markers if m not in app_image]
    if missing:
        raise SystemExit(f"STOP: Beta 4.4 linked markers missing: {missing}")
    for item in bank:
        if item["encoded"] not in app_image or app_image.count(item["encoded"]) != 1:
            raise SystemExit(f"STOP: exact Beta 4.4 source {item['letter']} payload missing/duplicated")

    stale = [x for x in (b"FM-1_920",b"FM-1_930",b"FM-1_931",b"FM-1_932",
                          b"BBOY STARTUP 920",b"BBOY STARTUP 930",b"BBOY STARTUP 931",b"BBOY STARTUP 932")
             if x in app_image]
    if stale:
        raise SystemExit(f"STOP: stale pre-4.4 identity survived: {stale}")
    if b"usb_update_mode" in app_image:
        raise SystemExit("STOP: mask-ROM usb_update_mode key reappeared")

    free = base.STOCK_APP_SLOT - len(app_image)
    if free < MIN_FREE_APP:
        raise SystemExit(f"STOP: Beta 4.4 leaves only {free} app bytes; minimum safety tail is {MIN_FREE_APP}")

    elf = BUILD / "bboy_beta43.elf"
    symbols = base.tc("common/bin/objdump","-t",elf)
    for sym in ("bb_chop_trigger","bb40_preview_mix_one","bb903_render_strip","bb903_ui_service",
                "bb410_track_select","bb410_chop_active_count","bb430_seq_service","bb430_seq_start",
                "bb430_seq_stop","bb430_seq_trigger_sampler","bb430_go_home","bb431_edit_current",
                "bb431_seq_clear_current","bb430_drum_keys","bb440_click_mix_one","bb440_dispatch_tick",
                "bb440_quantize_current","bb440_undo"):
        if not re.search(r"\b"+re.escape(sym)+r"$", symbols, re.M):
            raise SystemExit(f"STOP: Beta 4.4 required linked anchor missing: {sym}")

    candidate, pkgmeta = base.patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta44.fwsc"
    output.write_bytes(candidate)

    preflight = HW / "tools" / "preflight.py"
    result = subprocess.run([sys.executable,str(preflight),str(output)], cwd=ROOT, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (BUILD / "Beta44_Preflight.txt").write_text(result.stdout)
    print(result.stdout, end="")
    if result.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the Beta 4.4 candidate")

    write_report(pkgmeta, buildmeta, output, stock)
    print(f"Beta 4.4 source:   {GEN}")
    print(f"Beta 4.4 app:      {BUILD/'bboy_beta43.bin'}")
    print(f"Beta 4.4 package:  {output}")
    print(f"Build report:      {BUILD/'Beta44_Build_Report.txt'}")
    print(f"Preflight:         {BUILD/'Beta44_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta44 build report + Beta44 preflight report for review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
