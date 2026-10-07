#!/usr/bin/env python3
"""Build FM-1 B-Boy Hardware Beta 3.6 (five-voice embedded DX patch bank).

Beta 3.6 intentionally builds on the proven Beta 3.5/850 materialiser. It
retains the signed release-ramp fix, exact Dexed oscillator-pitch math,
64-sample clean mono handoff, static-LCD isolation and all recovery/package
gates, then adds only:

  * five embedded 155-byte VCED diagnostic voices;
  * PRESETS encoder (physical encoder 6) selects A..E;
  * patch changes take effect on the next note only.

The Beta 3.5 materialiser is loaded from the repository at build time and
normalised for the one historical key-region separator bug, so this overlay
also works against the recorded Beta 3.5 GitHub checkpoint.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import re
import subprocess
import sys
from pathlib import Path

THIS = Path(__file__).resolve()
ROOT = THIS.parents[3]
HW = ROOT / "hardware" / "ac791n"
TOOLS = HW / "tools"
B35_PATH = TOOLS / "build_beta35.py"
PRODUCT = "FM-1_860"
PATCH_COUNT = 5
PRESETS_ENCODER = 6

def load_beta35_seed():
    if not B35_PATH.is_file():
        raise SystemExit("STOP: hardware/ac791n/tools/build_beta35.py is required")
    src = B35_PATH.read_text()

    # Historical first 3.5 overlay used the wrong separator width when locating
    # bb_fm_from_keys(). Correct it in-memory without altering the user's file.
    src = src.replace(
        'main.find("\\n/* ---------------------------------------------------------------------------- */")',
        'main.find("\\n/* --------------------------------------------------------------------- */")',
    )

    # Turn the proven 3.5 builder into a 3.6 seed in-memory. All inherited
    # gates remain active; Voice A below deliberately stays the 3.5 F50/D14
    # diagnostic so those regression checks remain meaningful.
    replacements = (
        ("BETA 3.5", "BETA 3.6"),
        ("Beta 3.5", "Beta 3.6"),
        ("Beta35", "Beta36"),
        ("beta35", "beta36"),
        ("FM-1_850", PRODUCT),
    )
    for old, new in replacements:
        src = src.replace(old, new)

    ns = {
        "__name__": "build_beta36_seed",
        "__file__": str(B35_PATH),
        "__package__": None,
    }
    exec(compile(src, str(B35_PATH), "exec"), ns)
    needed = ("materialise_beta36", "build_app", "base", "BUILD", "GEN", "SLOOP",
              "PINNED_SLOOP", "fine_reference", "detune_reference")
    missing = [n for n in needed if n not in ns]
    if missing:
        raise SystemExit("STOP: transformed Beta 3.5 seed missing: " + ", ".join(missing))
    return ns

SEED = load_beta35_seed()
base = SEED["base"]
BUILD = SEED["BUILD"]
GEN = SEED["GEN"]
SLOOP = SEED["SLOOP"]
PINNED_SLOOP = SEED["PINNED_SLOOP"]
ORIG_MATERIALISE = SEED["materialise_beta36"]

def patch_name(v: list[int], name: bytes) -> None:
    if len(name) != 10:
        raise SystemExit(f"internal patch name must be 10 bytes: {name!r}")
    v[145:155] = list(name)

def reset_ops(v: list[int]) -> None:
    for op in range(6):
        off = op * 21
        v[off + 16] = 0
        v[off + 17] = 0
        v[off + 18] = 1
        v[off + 19] = 0
        v[off + 20] = 7

def set_op(v: list[int], op: int, *, out: int, mode: int = 0,
           coarse: int = 1, fine: int = 0, detune: int = 7) -> None:
    off = op * 21
    v[off + 16] = out
    v[off + 17] = mode
    v[off + 18] = coarse
    v[off + 19] = fine
    v[off + 20] = detune

def array_text(symbol: str, v: list[int]) -> str:
    if len(v) != 155:
        raise SystemExit(f"internal {symbol} length {len(v)} != 155")
    lines = []
    for start in range(0, 126, 21):
        lines.append("    " + ",".join(str(x) for x in v[start:start+21]) + ",")
    lines.append("    " + ",".join(str(x) for x in v[126:145]) + ",")
    lines.append("    " + ",".join(str(x) for x in v[145:155]))
    return (
        f"static const uint8_t {symbol}[155] = {{\n"
        + "\n".join(lines)
        + "\n};\n"
        + f'_Static_assert(sizeof({symbol}) == 155u, "{symbol} VCED length");\n'
    )

def parse_voice(src: str, symbol: str) -> list[int]:
    m = re.search(rf"static const uint8_t {re.escape(symbol)}\[155\] = \{{(.*?)\n\}};", src, re.S)
    if not m:
        raise SystemExit(f"STOP: {symbol} missing")
    vals = [int(x) for x in re.findall(r"\d+", m.group(1))]
    if len(vals) != 155:
        raise SystemExit(f"STOP: {symbol} has {len(vals)} bytes")
    return vals

def make_extra_voices(ref: list[int]) -> dict[str, list[int]]:
    # A = the hardware-proven Beta 3.5 reference voice; kept synthesis-identical.
    a = list(ref)
    patch_name(a, b"REF F50D14")

    # B = classic two-operator stack on algorithm 1:
    # OP2 (internal op4) ratio 2.00 modulates OP1 (internal op5) ratio 1.00.
    b = list(ref)
    reset_ops(b)
    set_op(b, 4, out=72, coarse=2)
    set_op(b, 5, out=99, coarse=1)
    b[134], b[135] = 0, 0
    patch_name(b, b"FM STACK  ")

    # C = direct feedback oscillator. Algorithm 32 makes internal op0 (DX OP6)
    # a carrier with feedback in/out, isolating the feedback kernel.
    c = list(ref)
    reset_ops(c)
    set_op(c, 0, out=99, coarse=1)
    c[134], c[135] = 31, 7
    patch_name(c, b"FEEDBACK  ")

    # D = fixed-frequency carrier at ~316.228 Hz, independent of key.
    d = list(ref)
    reset_ops(d)
    set_op(d, 5, out=99, mode=1, coarse=2, fine=50, detune=7)
    d[134], d[135] = 31, 0
    patch_name(d, b"FIXED316  ")

    # E = DX Algorithm 5: three independent modulator->carrier stacks.
    # Internal operators are DX OP6..OP1.
    e = list(ref)
    reset_ops(e)
    set_op(e, 0, out=60, coarse=3)  # OP6 -> OP5
    set_op(e, 1, out=75, coarse=1)
    set_op(e, 2, out=55, coarse=2)  # OP4 -> OP3
    set_op(e, 3, out=75, coarse=1)
    set_op(e, 4, out=50, coarse=4)  # OP2 -> OP1
    set_op(e, 5, out=75, coarse=1)
    e[134], e[135] = 4, 0           # DX algorithm 5 (zero-based 4)
    patch_name(e, b"MULTI ALG5")

    return {"A": a, "B": b, "C": c, "D": d, "E": e}

def validate_bank_source(src: str) -> dict:
    voices = {
        "A": parse_voice(src, "BB_DX7_PITCH_TEST_VOICE"),
        "B": parse_voice(src, "BB_DX7_FM_STACK_VOICE"),
        "C": parse_voice(src, "BB_DX7_FEEDBACK_VOICE"),
        "D": parse_voice(src, "BB_DX7_FIXED316_VOICE"),
        "E": parse_voice(src, "BB_DX7_MULTI_ALG5_VOICE"),
    }
    expected_names = {
        "A": b"REF F50D14",
        "B": b"FM STACK  ",
        "C": b"FEEDBACK  ",
        "D": b"FIXED316  ",
        "E": b"MULTI ALG5",
    }
    for k, v in voices.items():
        if bytes(v[145:155]) != expected_names[k]:
            raise SystemExit(f"STOP: Beta 3.6 voice {k} name mismatch")

    op1 = 5 * 21

    # A: exact 3.5 regression voice.
    if voices["A"][op1+17:op1+21] != [0, 1, 50, 14]:
        raise SystemExit("STOP: Voice A no longer matches Beta 3.5 F50/D14 reference")

    # B: OP2 modulator -> OP1 carrier, algorithm 1.
    b = voices["B"]
    if b[134:136] != [0, 0] or b[4*21+16] != 72 or b[5*21+16] != 99:
        raise SystemExit("STOP: Voice B FM stack topology mismatch")
    if b[4*21+17:4*21+21] != [0,2,0,7] or b[5*21+17:5*21+21] != [0,1,0,7]:
        raise SystemExit("STOP: Voice B FM stack pitch settings mismatch")

    # C: feedback carrier, algorithm 32 / feedback 7.
    c = voices["C"]
    if c[134:136] != [31, 7] or c[16] != 99:
        raise SystemExit("STOP: Voice C feedback settings mismatch")
    if any(c[op*21+16] for op in range(1,6)):
        raise SystemExit("STOP: Voice C must isolate the feedback operator")

    # D: 316.228 Hz fixed-frequency carrier.
    d = voices["D"]
    if d[134:136] != [31, 0] or d[op1+17:op1+21] != [1,2,50,7]:
        raise SystemExit("STOP: Voice D fixed-frequency settings mismatch")
    if d[op1+16] != 99 or any(d[op*21+16] for op in range(5)):
        raise SystemExit("STOP: Voice D must isolate fixed OP1")

    fixed_log = (4458616 * (2 * 100 + 50)) >> 3
    std69 = 50857777 + ((1 << 24) // 12) * 69
    fixed_hz = 440.0 * (2.0 ** ((fixed_log - std69) / float(1 << 24)))
    if not (316.20 < fixed_hz < 316.25):
        raise SystemExit(f"STOP: Voice D fixed-frequency regression failed: {fixed_hz}")

    # E: three-stack algorithm 5.
    e = voices["E"]
    if e[134:136] != [4, 0]:
        raise SystemExit("STOP: Voice E must be DX algorithm 5 / feedback 0")
    if [e[op*21+16] for op in range(6)] != [60,75,55,75,50,75]:
        raise SystemExit("STOP: Voice E operator-level topology mismatch")

    required_source = [
        "#define BB_PATCH_COUNT 5u",
        "#define BB_PRESETS_ENCODER 6u",
        "BB_DX7_VOICE_BANK[BB_PATCH_COUNT]",
        "BB_DX7_VOICE_BANK[bb_patch_index]",
        "bb_patch_select_steps",
        "fm1_in.enc_steps[BB_PRESETS_ENCODER]",
        '"PATCH BANK 5"',
        '"PRESETS PATCH SELECT"',
    ]
    missing = [x for x in required_source if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 3.6 patch-bank source gates missing: {missing}")

    return {"fixed_hz": fixed_hz, "voices": voices}

def materialise_beta36():
    hashes = ORIG_MATERIALISE()
    main_path = GEN / "bboy_beta36.c"
    main = main_path.read_text()

    # Keep the 3.5 pitch-test VCED as Voice A so all inherited pitch gates still
    # validate the exact hardware-proven diagnostic.
    ref = parse_voice(main, "BB_DX7_PITCH_TEST_VOICE")
    voices = make_extra_voices(ref)

    # Rename A's patch name only; its synthesis bytes remain identical.
    m = re.search(r"static const uint8_t BB_DX7_PITCH_TEST_VOICE\[155\] = \{(.*?)\n\};", main, re.S)
    if not m:
        raise SystemExit("STOP: Beta 3.6 could not locate reference voice")
    a_text = array_text("BB_DX7_PITCH_TEST_VOICE", voices["A"])
    assert_pos = main.find("_Static_assert", m.end())
    assert_end = main.find("\n", assert_pos)
    if assert_pos < 0 or assert_end < 0:
        raise SystemExit("STOP: Beta 3.6 reference voice static assert missing")
    main = main[:m.start()] + a_text.rstrip() + main[assert_end:]

    extras = "\n\n".join([
        array_text("BB_DX7_FM_STACK_VOICE", voices["B"]).rstrip(),
        array_text("BB_DX7_FEEDBACK_VOICE", voices["C"]).rstrip(),
        array_text("BB_DX7_FIXED316_VOICE", voices["D"]).rstrip(),
        array_text("BB_DX7_MULTI_ALG5_VOICE", voices["E"]).rstrip(),
        """static const uint8_t *const BB_DX7_VOICE_BANK[BB_PATCH_COUNT] = {
    BB_DX7_PITCH_TEST_VOICE,
    BB_DX7_FM_STACK_VOICE,
    BB_DX7_FEEDBACK_VOICE,
    BB_DX7_FIXED316_VOICE,
    BB_DX7_MULTI_ALG5_VOICE
};""",
    ])

    # Globals: selector is intentionally independent of the voice engine.
    g_anchor = "static volatile uint8_t bb_mono_handoff_pending;"
    if g_anchor not in main:
        raise SystemExit("STOP: Beta 3.6 mono-handoff global anchor missing")
    main = main.replace(
        g_anchor,
        g_anchor + "\n#define BB_PATCH_COUNT 5u\n#define BB_PRESETS_ENCODER 6u\n"
        "static volatile uint8_t bb_patch_index;",
        1,
    )

    # Insert four extra VCEDs + pointer bank directly after the reference voice.
    ref_assert = '_Static_assert(sizeof(BB_DX7_PITCH_TEST_VOICE) == 155u, "DX7 pitch-test VCED length");'
    if ref_assert not in main:
        raise SystemExit("STOP: Beta 3.6 reference assert anchor missing")
    main = main.replace(ref_assert, ref_assert + "\n\n" + extras, 1)

    # New binary-visible markers. Keep the old 3.5 screen string as a
    # regression marker because the inherited 3.5 build gate still expects it.
    marker = 'static const char BB_PITCH_DIAG_MARKER[] __attribute__((used)) = "PITCH DIAGNOSTIC F50 D14";'
    marker_add = marker + """
static const char BB_PATCH_BANK_MARKER[] __attribute__((used)) = "PATCH BANK 5";
static const char BB_PRESET_SELECT_MARKER[] __attribute__((used)) = "PRESETS PATCH SELECT";
static const char BB_FIXED316_MARKER[] __attribute__((used)) = "FIXED 316HZ";
static const char BB_ALG5_MARKER[] __attribute__((used)) = "ALG5 MULTISTACK";
static const char BB_35_SCREEN_REGRESSION_MARKER[] __attribute__((used)) = "DX7 F50 D14 + MONO";"""
    if marker not in main:
        raise SystemExit("STOP: Beta 3.6 marker anchor missing")
    main = main.replace(marker, marker_add, 1)

    # Patch selection is next-note only. A held voice is never rebuilt here.
    selector_anchor = "static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)"
    selector_fn = r"""static __attribute__((noinline,used)) void bb_patch_select_steps(int32_t steps)
{
    int32_t n;
    if (!steps) return;
    n = (int32_t)bb_patch_index + steps;
    while (n < 0) n += (int32_t)BB_PATCH_COUNT;
    while (n >= (int32_t)BB_PATCH_COUNT) n -= (int32_t)BB_PATCH_COUNT;
    bb_patch_index = (uint8_t)n;
}

"""
    if selector_anchor not in main:
        raise SystemExit("STOP: Beta 3.6 start-now anchor missing")
    main = main.replace(selector_anchor, selector_fn + selector_anchor, 1)

    old_init = "bb_msfa_voice_init(&bb_voice, BB_DX7_PITCH_TEST_VOICE, (uint8_t)(53u + key), 100u);"
    new_init = "bb_msfa_voice_init(&bb_voice, BB_DX7_VOICE_BANK[bb_patch_index], (uint8_t)(53u + key), 100u);"
    if old_init not in main:
        raise SystemExit("STOP: Beta 3.6 voice-init anchor missing")
    main = main.replace(old_init, new_init, 1)

    # Consume PRESETS encoder 6 as the patch selector; all other encoder deltas
    # are still discarded exactly as in the frozen static-LCD baseline.
    old_enc = """        for (e=0; e<FM1_NENC; e++)
            fm1_in.enc_steps[e]=0;"""
    new_enc = """        {
            int32_t preset_steps = fm1_in.enc_steps[BB_PRESETS_ENCODER];
            fm1_in.enc_steps[BB_PRESETS_ENCODER] = 0;
            if (preset_steps) bb_patch_select_steps(preset_steps);
        }
        for (e=0; e<FM1_NENC; e++)
            if (e != BB_PRESETS_ENCODER) fm1_in.enc_steps[e]=0;"""
    if old_enc not in main:
        raise SystemExit("STOP: Beta 3.6 encoder-consume anchor missing")
    main = main.replace(old_enc, new_enc, 1)

    init_anchor = "bb_last_key = 0xFFu;"
    pos = main.rfind(init_anchor)
    if pos < 0:
        raise SystemExit("STOP: Beta 3.6 cstart patch-init anchor missing")
    main = main[:pos] + init_anchor + "\n    bb_patch_index = 0u;" + main[pos+len(init_anchor):]

    # Static boot/recovery screen may be updated because it is drawn before
    # normal audio starts (or after audio has been stopped).
    main = main.replace("HARDWARE BETA 3.3", "HARDWARE BETA 3.6")
    main = main.replace("MSFA CORE READY", "MSFA PATCH BANK")
    main = main.replace("GAIN RAMP TEST", "PRESETS KNOB A-E")
    main = main.replace("LISTEN FOR RELEASE POP", "PATCH TAKES NEXT NOTE")
    main = main.replace("DX7 F50 D14 + MONO", "5 VOICES + CLEAN MONO")

    main_path.write_text(main)
    validate_bank_source(main)

    # Refresh the generated main hash returned to inherited metadata.
    hashes["bboy_beta36.c"] = hashlib.sha256(main_path.read_bytes()).hexdigest()
    return hashes

# Inject our materialiser into the transformed 3.5 build_app's globals.
SEED["materialise_beta36"] = materialise_beta36

def write_report(meta: dict, buildmeta: dict, bankmeta: dict, output: Path, stock: Path) -> None:
    sh = buildmeta["source_hashes"]
    lines = [
        "FM-1 B-BOY HARDWARE BETA 3.6 - FIVE-VOICE PATCH BANK - BUILD REPORT",
        "==================================================================",
        "",
        f"Candidate:       {output}",
        f"Package ID:      {meta['product']}",
        f"Package SHA256:  {meta['package_sha256']}",
        f"Package bytes:   {meta['package_bytes']}",
        f"App bytes:       {meta['app_bytes']} / {meta['app_slot']} stock slot",
        f"RAM data+bss:    {buildmeta['ram_data_bss']} / {96*1024}",
        f"RAM flash code:  {buildmeta['ram_text']} / {0x6000}",
        f"Entry point:     0x{buildmeta['entry']:08X}",
        f"Stock source:    {stock}",
        f"Stock SHA256:    {meta['stock_sha256']}",
        f"SLOOP HAL pin:   {buildmeta['sloop_commit']}",
        f"Dexed/msfa ref:  {SEED['DEXED_REF']}",
        "",
        "GENERATED SOURCE SNAPSHOT",
        "-------------------------",
        f"bboy_beta36.c SHA256:            {sh['bboy_beta36.c']}",
        f"bboy_msfa_core.c SHA256:         {sh['bboy_msfa_core.c']}",
        f"bboy_msfa_core.h SHA256:         {sh['bboy_msfa_core.h']}",
        f"bboy_msfa_pitch_tables.h SHA256: {sh['bboy_msfa_pitch_tables.h']}",
        "Source snapshot directory: hardware/ac791n/build/beta36_src/",
        "",
        "BETA 3.6 PATCH-BANK TARGET",
        "--------------------------",
        "PASS - complete hardware-proven Beta 3.5 / FM-1_850 synthesis baseline retained",
        "PASS - signed falling-gain interpolation regression fix retained",
        "PASS - hardware-proven 64-sample clean mono handoff retained",
        f"PASS - exact pinned-Dexed ratio fine table verified ({buildmeta['fine_vectors']} values)",
        f"PASS - exact pinned-Dexed ratio detune table verified ({buildmeta['detune_vectors']} values)",
        "PASS - Voice A: Beta 3.5 FINE 50 / DETUNE 14 single-carrier reference retained",
        "PASS - Voice B: algorithm 1 two-operator FM stack (OP2 ratio 2 -> OP1 ratio 1)",
        "PASS - Voice C: algorithm 32 isolated feedback carrier, feedback 7",
        f"PASS - Voice D: algorithm 32 fixed-frequency carrier ~{bankmeta['fixed_hz']:.3f} Hz",
        "PASS - Voice E: DX algorithm 5 three independent modulator/carrier stacks",
        "PASS - physical PRESETS encoder 6 selects A..E with wraparound",
        "PASS - patch selection is next-note only; sounding voice is not rebuilt",
        "PASS - clean mono overlap handoff remains the only live voice-restart path",
        "PASS - normal-mode LCD traffic remains disabled after audio starts",
        "",
        "RECOVERY / PACKAGE GATES",
        "------------------------",
        "PASS - target app fits the exact stock V15 app.bin slot",
        "PASS - stock V15 app-area geometry retained",
        "PASS - UBOOT/config flash head retained byte-for-byte",
        "PASS - VM/BTIF/USR/key_mac side of flash retained byte-for-byte",
        "PASS - official stock V15 ota.bin retained byte-for-byte",
        "PASS - OTA app writes remain restricted to staging 0xE0000..0xE5000",
        "PASS - OCT- boot recovery retained",
        "PASS - OCT-/OCT+ 3 s application recovery retained",
        "PASS - mask-ROM UBOOT soft-key remains ignored",
        "PASS - mask-ROM usb_update_mode key absent from linked app image",
        "PASS - RAM flash-driver section contains no call instructions",
        "",
        "HARDWARE TEST MODEL",
        "-------------------",
        "Boot selection is Voice A. PRESETS clockwise advances A -> B -> C -> D -> E -> A;",
        "counter-clockwise goes the other way. Selection affects the next note only.",
        "A should match Beta 3.5 (lowest key ~C4 slightly sharp).",
        "B should sound clearly brighter/more complex from true FM modulation.",
        "C should sound strongly feedback-shaped / buzzy compared with A.",
        f"D should remain at ~{bankmeta['fixed_hz']:.3f} Hz on every physical key.",
        "E should sound distinctly richer from three simultaneous Algorithm-5 FM stacks.",
        "No voice should reintroduce release pops or mono overlap/retrigger clicks.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until the generated .fwsc and both reports have been reviewed.",
        "",
    ]
    (BUILD / "Beta36_Build_Report.txt").write_text("\n".join(lines))

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True, help="official M-VAVE V15 FM-1.fwsc")
    args = ap.parse_args()
    stock = args.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")

    if base.use_docker():
        chk = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image, buildmeta = SEED["build_app"]()

    # Additional Beta 3.6 source and linked-image gates.
    src = (GEN / "bboy_beta36.c").read_text()
    bankmeta = validate_bank_source(src)
    required_markers = [
        b"PATCH BANK 5",
        b"PRESETS PATCH SELECT",
        b"FIXED 316HZ",
        b"ALG5 MULTISTACK",
        b"REF F50D14",
        b"FM STACK  ",
        b"FEEDBACK  ",
        b"FIXED316  ",
        b"MULTI ALG5",
    ]
    missing_markers = [m.decode("ascii") for m in required_markers if m not in app_image]
    if missing_markers:
        raise SystemExit(f"STOP: Beta 3.6 linked patch-bank markers missing: {missing_markers}")

    elf = BUILD / "bboy_beta36.elf"
    symbols = base.tc("common/bin/objdump", "-t", elf)
    if not re.search(r"\bbb_patch_select_steps$", symbols, re.M):
        raise SystemExit("STOP: Beta 3.6 patch selector anchor did not survive link")

    candidate, meta = base.patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta36.fwsc"
    output.write_bytes(candidate)

    preflight = HW / "tools" / "preflight.py"
    result = subprocess.run(
        [sys.executable, str(preflight), str(output)], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    (BUILD / "Beta36_Preflight.txt").write_text(result.stdout)
    print(result.stdout, end="")
    if result.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the Beta 3.6 candidate")

    write_report(meta, buildmeta, bankmeta, output, stock)
    print(f"Beta 3.6 source:   {GEN}")
    print(f"Beta 3.6 app:      {BUILD / 'bboy_beta36.bin'}")
    print(f"Beta 3.6 package:  {output}")
    print(f"Build report:      {BUILD / 'Beta36_Build_Report.txt'}")
    print(f"Preflight:         {BUILD / 'Beta36_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta36 build report + Beta36 preflight report for review.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
