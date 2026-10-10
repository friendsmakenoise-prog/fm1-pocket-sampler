#!/usr/bin/env python3
"""B-Boy FM-1 Hardware Beta 4.5: live FM held-note duration capture.

Imports the frozen Beta 4.4 builder; does not modify its source files or
output files. Rebuilds from the proven 4.3.2 seed + frozen 4.4 overlays.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import FunctionType

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODPATH = HERE / "build_beta44.py"
PRODUCT = "FM-1_945"
MIN_FREE_APP = 8192

if not MODPATH.is_file():
    raise SystemExit("STOP: Beta 4.4 builder missing. Install full Beta 4.4 source first.")
spec = importlib.util.spec_from_file_location("bboy_frozen_beta44", MODPATH)
if spec is None or spec.loader is None:
    raise SystemExit("STOP: Cannot load frozen Beta 4.4 builder")
b44 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b44)

# Do not change the frozen beta44 module or its on-disk fragments.
original_materialise = b44.materialise_beta44


def replace_once(src: str, old: str, new: str, context: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"STOP: Beta 4.5 {context}: expected one anchor, got {n}")
    return src.replace(old, new, 1)


def patch_c_function(src: str, sig: str, from_text: str, to_text: str, context: str) -> str:
    if src.count(sig) != 1:
        raise SystemExit(f"STOP: Beta 4.5 {context}: function anchor missing/nonunique")
    start = src.index(sig)
    brace = src.index("{", start + len(sig))
    end = b44._find_matching_brace(src, brace) + 1
    block = src[start:end]
    block = replace_once(block, from_text, to_text, context)
    return src[:start] + block + src[end:]


# No dynamic allocation. One pending note (consistent with the present
# monophonic FM hardware lane). 96 PPQN tick count already exists in Beta 4.4.
FM_GLOBALS = r'''
static const char BB445_HELD_MARKER[] __attribute__((used)) = "FM HELD NOTE CAPTURE 945";
static uint8_t bb445_fm_pending;
static uint8_t bb445_fm_key;
static uint8_t bb445_fm_step;
static uint32_t bb445_fm_start_tick;
'''

FM_HELPERS = r'''
/* Live physical key-down/keyup duration capture for the monophonic FM lane.
 * A note's start placement remains FREE/CURR/QNTZ from Beta 4.4.
 * Duration is measured independently in absolute 96-PPQN transport ticks.
 * A subsequent note closes the preceding mono note. Step entry is unchanged.
 */
static void bb445_fm_finish(void)
{
    uint32_t dt,g,gate,step;
    if (!bb445_fm_pending) return;
    bb445_fm_pending=0u;
    if (!bb440_recording_active || !bb430_seq_running ||
        bb440_record_track!=BB430_TRACK_FM) return;
    step=(uint32_t)bb445_fm_step;
    if (step>=BB430_SEQ_STEPS || bb430_seq_event[BB430_TRACK_FM][step]!=bb445_fm_key) return;
    dt=bb440_transport_tick-bb445_fm_start_tick;
    if (!dt) dt=1u;
    g=bb440_grid_ticks(bb440_seq_grid[BB430_TRACK_FM]);
    gate=(dt*100u+g/2u)/g;
    if (gate<10u) gate=10u;
    if (gate>6400u) gate=6400u;
    bb440_fm_gate[step]=(uint16_t)gate;
    bb431_seq_mark(BB440_INFO_MASK);
}

static void bb445_fm_press(uint32_t key)
{
    uint32_t step;
    if (bb445_fm_pending) {
        if (bb445_fm_key==key) return;
        bb445_fm_finish();
    }
    if (key>=27u || !bb440_recording_active || !bb430_seq_running ||
        bb440_record_track!=BB430_TRACK_FM) return;
    step=(uint32_t)bb440_seq_edit_step[BB430_TRACK_FM];
    if (step>=BB430_SEQ_STEPS || bb430_seq_event[BB430_TRACK_FM][step]!=key) return;
    bb445_fm_pending=1u;
    bb445_fm_key=(uint8_t)key;
    bb445_fm_step=(uint8_t)step;
    bb445_fm_start_tick=bb440_transport_tick;
    bb440_fm_gate[step]=75u;
}

static void bb445_fm_poll_release(uint32_t notes)
{
    if (bb445_fm_pending && !(notes&(1u<<bb445_fm_key))) bb445_fm_finish();
}
'''


def patch_held_fm(src: str) -> str:
    # Exact baselines: refuse newer/stale/unknown sources instead of guessing.
    if src.count('"BBOY STARTUP 940"') != 1 or src.count('"SEQ DESKTOP PARITY 940"') != 1:
        raise SystemExit("STOP: Beta 4.4 source identity mismatch; unsafe to patch")
    src = replace_once(src, '"BBOY STARTUP 940"', '"BBOY STARTUP 945"', "startup identity")
    src = replace_once(src, '"SEQ DESKTOP PARITY 940"', '"SEQ DESKTOP PARITY 945"', "parity marker")
    src = src.replace("FM-1_940", "FM-1_945")
    src = replace_once(src, "static uint8_t bb440_undo_edit_step;",
                       "static uint8_t bb440_undo_edit_step;\n" + FM_GLOBALS,
                       "FM record globals")
    src = replace_once(src, "static void bb430_seq_keys(uint32_t notes)",
                       FM_HELPERS + "\nstatic void bb430_seq_keys(uint32_t notes)",
                       "FM note helpers")
    # Capture releases BEFORE new press, retaining first-note and WAIT semantics.
    sig = "static void bb430_seq_keys(uint32_t notes)"
    original = """        bb_sample_from_keys(0u); bb_fm_from_keys(notes);
        for (k=0u;k<27u;k++) if (pressed&(1u<<k)) { bb440_handle_key_event(k); break; }"""
    updated = """        bb_sample_from_keys(0u); bb_fm_from_keys(notes);
        bb445_fm_poll_release(notes);
        for (k=0u;k<27u;k++) if (pressed&(1u<<k)) {
            bb440_handle_key_event(k); bb445_fm_press(k); break;
        }"""
    src = patch_c_function(src, sig, original, updated, "FM key-down/up routing")
    src = patch_c_function(src,
                           "static __attribute__((noinline,used)) void bb430_seq_stop(void)",
                           "    bb430_seq_noteoff_fm();",
                           "    bb445_fm_pending=0u;\n    bb430_seq_noteoff_fm();",
                           "STOP cancels incomplete FM note")
    # The base validator must still validate 4.4's unchanged timing and source
    # layout, but against its own frozen identity strings.
    frozen = src.replace('"BBOY STARTUP 945"','"BBOY STARTUP 940"').replace(
        '"SEQ DESKTOP PARITY 945"','"SEQ DESKTOP PARITY 940"').replace("FM-1_945","FM-1_940")
    b44.validate_beta44_source(frozen)
    required = ("BB445_HELD_MARKER", "bb445_fm_finish(void)", "bb445_fm_press(uint32_t key)",
                "bb445_fm_poll_release(notes);", "bb445_fm_press(k);", "bb445_fm_pending=0u;")
    missing = [x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 4.5 held-note source gates missing: {missing}")
    if "FM-1_940" in src or '"BBOY STARTUP 940"' in src:
        raise SystemExit("STOP: stale Beta 4.4 application identity")
    return src


def materialise_beta45():
    hashes = original_materialise()  # Retained-payload & Beta 4.4 validators run.
    path = b44.GEN / "bboy_beta43.c"
    original = path.read_text()
    result = patch_held_fm(original)
    # All inherited sample/drum code and audio payloads remain bit-identical.
    drums = b44.DRUM["read_bank"]()
    b44.validate_beta44_retained_payloads(original, result, drums)
    path.write_text(result)
    hashes["bboy_beta43.c"] = hashlib.sha256(path.read_bytes()).hexdigest()

    # The legacy link runs with --gc-sections. Keep the single original
    # FM note-on entry (not a copy/shim) in the output ELF so both live playing
    # and sequencer dispatch continue to share the proven Beta 4.4 path.
    #
    # This edits ONLY the freshly materialised Beta 4.5 linker map: the
    # Beta 4.4 linker template and its known-good firmware stay untouched.
    note_sig = "static __attribute__((noinline,used)) void bb_fm_note_on(uint32_t key)"
    if result.count(note_sig) != 1 or result.count("bb_fm_note_on((uint32_t)ev);") != 1:
        raise SystemExit("STOP: Beta 4.5 lost original FM note-on or live sequencer call")
    linker_path = b44.GEN / "app.ld"
    linker_text = linker_path.read_text()
    old_text = "        KEEP(*(.text.crt0))\\n        *(.text*)".replace("\\n", "\n")
    new_text = "        KEEP(*(.text.crt0))\\n        KEEP(*(.text.bb_fm_note_on))\\n        *(.text*)".replace("\\n", "\n")
    linker_text = replace_once(linker_text, old_text, new_text,
                               "FM note-on link-section retention")
    linker_path.write_text(linker_text)
    hashes["app.ld"] = hashlib.sha256(linker_path.read_bytes()).hexdigest()
    return hashes

b44.SEED["materialise_beta43"] = materialise_beta45


def install_beta45_link_identity_gate() -> None:
    """Promote exactly one inherited linked-image identity marker, fail closed.

    Beta 4.3.2's inherited build_app() has a required_markers list. Depending
    on the Mac's CPython version, its byte literals may be individual entries
    in co_consts OR packed in one immutable tuple in co_consts. FIX1 assumed
    only the first representation and rejected the real builder before compile.

    Identify the actual linked-image marker guard by its original error string,
    variable names and neighbouring stock OTA/success markers, then change
    only the exact b'FM-1_940' byte literal in a cloned code object. No source,
    compiled image, unrelated guard or frozen Beta 4.4 builder is rewritten.
    """
    old, new = b"FM-1_940", b"FM-1_945"
    original = b44.SEED["build_app"]
    code = original.__code__
    constants = code.co_consts

    if not {"required_markers", "marker_missing"}.issubset(code.co_varnames):
        raise SystemExit("STOP: Beta 4.5 inherited linked-image marker validator changed")
    if not any(type(c) is str and "required Beta 4.3.2 markers missing from linked app" in c
               for c in constants):
        raise SystemExit("STOP: Beta 4.5 inherited linked-image failure guard changed")

    def members(c):
        return c if type(c) is tuple else (c,)

    # Required build_app linked-image markers also require the official OTA
    # loader signature and the firmware update success signature. Both must
    # survive. They are not changed by this patch.
    required_neighbours = (b"ota-FM-1_015", b"success")
    all_bytes = [v for c in constants for v in members(c) if type(v) is bytes]
    if any(n not in all_bytes for n in required_neighbours):
        raise SystemExit("STOP: Beta 4.5 inherited marker neighbours missing")

    hits = [(i, j) for i, c in enumerate(constants)
            for j, v in enumerate(members(c)) if type(v) is bytes and v == old]
    if len(hits) != 1:
        raise SystemExit(
            "STOP: Beta 4.5 expected exactly one inherited FM-1_940 "
            f"linked-app guard; found {len(hits)}. Frozen validation unchanged."
        )
    i, j = hits[0]
    item = constants[i]
    # Packed-tuple form: verify this is the required_markers list itself,
    # not an unrelated byte constant with the same identifier.
    if type(item) is tuple and any(n not in item for n in required_neighbours):
        raise SystemExit("STOP: Beta 4.5 ambiguous FM-1_940 constant tuple")

    replacement = list(constants)
    if type(item) is tuple:
        nested = list(item)
        nested[j] = new
        replacement[i] = tuple(nested)
    elif type(item) is bytes:
        replacement[i] = new
    else:
        raise SystemExit("STOP: Beta 4.5 unsupported compiled marker shape")

    promoted = code.replace(co_consts=tuple(replacement))
    rebuilt = FunctionType(promoted, original.__globals__, original.__name__,
                           original.__defaults__, original.__closure__)
    rebuilt.__kwdefaults__ = original.__kwdefaults__
    rebuilt.__annotations__ = original.__annotations__.copy()
    updated_bytes = [v for c in promoted.co_consts for v in members(c) if type(v) is bytes]
    if updated_bytes.count(new) != 1 or old in updated_bytes:
        raise SystemExit("STOP: Beta 4.5 linked identity promotion postcheck failed")
    if promoted.co_code != code.co_code or promoted.co_names != code.co_names or \
       promoted.co_varnames != code.co_varnames:
        raise SystemExit("STOP: Beta 4.5 inherited validator altered beyond marker")
    b44.SEED["build_app"] = rebuilt


# Promote the embedded-check expectation, never remove that check.
install_beta45_link_identity_gate()


def validate_beta45_source_bank(src: str, bank: list[dict]) -> None:
    """Run the FULL inherited source-bank validator with its own startup token.

    The Beta 4.3.2 source-bank checker may have been promoted to a later
    baseline identity by the user's existing builder chain. We must derive its
    actual exact required C string, not hard-code an assumed historic version.
    Only the one startup-marker string in a disposable validation copy of src
    is adapted; all sound-bank/payload assertions execute unchanged.
    """
    current = '"BBOY STARTUP 945"'
    if src.count(current) != 1:
        raise SystemExit("STOP: Beta 4.5 source has no unique BBOY STARTUP 945 identity")

    def flat_constants(value):
        if type(value) in (tuple, list, frozenset):
            for item in value:
                yield from flat_constants(item)
        elif type(value) is str:
            yield value

    constants = list(flat_constants(b44.B42_VALIDATE.__code__.co_consts))
    candidates = [v for v in constants if v in ('"BBOY STARTUP 932"',
                                                  '"BBOY STARTUP 940"')]
    if len(candidates) != 1:
        raise SystemExit("STOP: Beta 4.5 cannot uniquely identify inherited "
                         "Beta 4.3.2 source-bank startup validation token: "
                         + repr(candidates))
    expected = candidates[0]
    if expected in src:
        raise SystemExit("STOP: Beta 4.5 source contains an old startup token")
    validation_copy = src.replace(current, expected, 1)
    if validation_copy.count(expected) != 1 or current in validation_copy:
        raise SystemExit("STOP: Beta 4.5 source-bank identity adaptation failed")
    b44.B42_VALIDATE(validation_copy, bank)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True)
    args = ap.parse_args()
    stock = args.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != b44.base.STOCK_SHA256:
        raise SystemExit("STOP: official stock V15 SHA mismatch")
    bank = b44.SOURCE_BANK()
    if b44.base.use_docker():
        r = subprocess.run(["docker", "info"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if r.returncode:
            raise SystemExit("STOP: Docker Desktop must be running for the toolchain")

    image, meta = b44.SEED["build_app"]()
    src = (b44.GEN / "bboy_beta43.c").read_text()
    b44.DXBANK["validate_bank_source"](src)
    drums = b44.DRUM["read_bank"]()
    b44.B432_FINAL_DRUM(src, drums)
    validate_beta45_source_bank(src, bank)
    # Re-run all inherited Beta 4.4 validators with only identity normalized.
    frozen = src.replace('"BBOY STARTUP 945"','"BBOY STARTUP 940"').replace(
        '"SEQ DESKTOP PARITY 945"','"SEQ DESKTOP PARITY 940"').replace("FM-1_945", "FM-1_940")
    b44.validate_beta44_source(frozen)
    for marker in (b"BBOY STARTUP 945",b"FM HELD NOTE CAPTURE 945",b"SEQ DESKTOP PARITY 945",
                   b"96 PPQN TRANSPORT",b"REC OVR WAIT",b"FREE CURR QNTZ",b"CLICK COUNTIN UNDO",
                   b"APPLY QUANTISE FX",b"SEQ TOOLS HALF DOUBLE",b"DR MULTIHIT STEP MASK",
                   b"FM SEQ NOTE GATE EDIT",b"ALL PAGE LIVE STRIP UI",
                   b"ABC DISTINCT SOURCE BANK",b"DESKTOP HOME PARITY"):
        if marker not in image:
            raise SystemExit(f"STOP: missing compiled marker: {marker!r}")
    for item in bank:
        if image.count(item["encoded"])!=1:
            raise SystemExit(f"STOP: source payload {item['letter']} lost or duplicated")
    for bad in (b"FM-1_920",b"FM-1_930",b"FM-1_931",b"FM-1_932",b"FM-1_940",
                b"BBOY STARTUP 920",b"BBOY STARTUP 930",b"BBOY STARTUP 931",
                b"BBOY STARTUP 932",b"BBOY STARTUP 940",b"usb_update_mode"):
        if bad in image:
            raise SystemExit(f"STOP: forbidden compiled marker: {bad!r}")
    free = b44.base.STOCK_APP_SLOT-len(image)
    if free<MIN_FREE_APP:
        raise SystemExit(f"STOP: insufficient stock app tail {free} (minimum {MIN_FREE_APP})")
    elf = b44.BUILD / "bboy_beta43.elf"
    symbols = b44.base.tc("common/bin/objdump", "-t", elf)
    for sym in ("bb_chop_trigger","bb40_preview_mix_one","bb903_render_strip","bb903_ui_service",
                "bb410_track_select","bb410_chop_active_count","bb430_seq_service","bb430_seq_start",
                "bb430_seq_stop","bb430_seq_trigger_sampler","bb430_go_home","bb431_edit_current",
                "bb431_seq_clear_current","bb430_drum_keys","bb440_click_mix_one","bb440_dispatch_tick",
                "bb440_quantize_current","bb440_undo"):
        if not re.search(r"\b"+re.escape(sym)+r"$",symbols,re.M):
            raise SystemExit(f"STOP: missing linked baseline symbol: {sym}")
    candidate,pkgmeta = b44.base.patch_stock_fwsc(stock_raw,image,PRODUCT)
    out=b44.BUILD/"FM1_BBoy_Hardware_Beta45.fwsc"
    out.write_bytes(candidate)
    preflight = b44.HW / "tools" / "preflight.py"
    r=subprocess.run([sys.executable,str(preflight),str(out)],cwd=ROOT,text=True,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (b44.BUILD/"Beta45_Preflight.txt").write_text(r.stdout)
    print(r.stdout,end="")
    if r.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit("STOP: stock/boot preflight rejected Beta 4.5 candidate")
    lines=[
        "FM-1 B-BOY HARDWARE BETA 4.5 — FM HELD-NOTE CAPTURE — BUILD REPORT",
        "=====================================================================", "",
        f"Candidate:       {out}",f"Package ID:      {pkgmeta['product']}",
        f"Package SHA256:  {pkgmeta['package_sha256']}",
        f"Package bytes:   {pkgmeta['package_bytes']}",
        f"App bytes:       {pkgmeta['app_bytes']} / {pkgmeta['app_slot']}",
        f"Free app tail:   {free}",f"RAM data+bss:    {meta['ram_data_bss']} / 98304",
        f"RAM flash code:  {meta['ram_text']} / 24576",
        f"Entry point:     0x{meta['entry']:08X}",
        f"Stock SHA256:    {pkgmeta['stock_sha256']}",
        f"SLOOP HAL pin:   {meta['sloop_commit']}","",
        "SOURCE GATES: PASS — unchanged Beta 4.4 retained payloads and sequencer source guards",
        "COMPILED GATES: PASS — FM held capture + desktop parity and 96 PPQN markers",
        "SAFETY GATES: PASS — app size tail, frozen stock V15 patcher and preflight",
        "",
        "NEW: FM SEQ now measures key-down to key-up durations at 96 PPQN.",
        "NEW: subsequent monophonic key-down ends the prior recorded FM note.",
        "PRESERVED: independent FREE/CURR/QNTZ start placement and K4 manual gate edit.",
        "PRESERVED: full Beta 4.4 click, 5-track sequencer, mixer and recovery baseline.","",
        "KNOWN LIMITS: FM synth lane is monophonic; this does not change FM voice envelopes.",
        "KNOWN LIMITS: data is volatile; patterns disappear after power-off.",
        "KNOWN LIMITS: no source/edit overwrite of Beta 4.4 package or reports.","",
        "HARDWARE TEST: compare 1/16, 1/8, 1/4 held-note recording against Beta 4.4.",
        "HARDWARE TEST: verify release on next key; WAIT; count-in; FREE; QNTZ; click and drums.",
        "HARDWARE TEST: ensure audio doesn't hang or click on stop and transport restart.","",
        "Do not flash until firmware, this build report and preflight are independently reviewed.",
    ]
    (b44.BUILD/"Beta45_Build_Report.txt").write_text("\n".join(lines)+"\n")
    print(f"Beta 4.5 candidate: {out}")
    print("DO NOT FLASH YET; upload Beta45 .fwsc + build report + preflight.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
