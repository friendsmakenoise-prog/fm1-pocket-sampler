#!/usr/bin/env python3
"""FM816 LED/LCD scheduler audit: READ ONLY, no firmware link or device access.

Checks that the proposed MPC theme and 16-row LCD experiments preserve
the physical button/LED scan, LED state logic, entire normal foreground loop,
audio service and actual sequencer/waveform renderers BYTE FOR BYTE.
Reports only *modelled* scan-duty examples; no runtime frequency is measured.
This does not claim to fix flicker or to approve a flashable candidate.
"""
from __future__ import annotations

import json
import re
import sys

import beta136_fm816_mpc_review as builder

# These exact functions must remain unchanged by EVERY GUI/LCD variant.
PROTECTED = (
    "bb64_input_scan",       # GPIO shift-register LED and key scan
    "bb430_set_leds",        # page-specific physical button lighting
    "normal_loop",           # CPU scheduling of input/audio/LCD
    "bb_audio_service",     # DMA audio priority
    "bb430_home_controls",  # active page/encoder mapping
    "bb430_render_seq",     # A/B/C/FM 64-step sequencer
    "bb65_render_seq",      # independent Bass lane
    "bb52_render",          # drum lane UI
    "bb903_render_wave",    # sample waveform and markers
    "bb903_render_edit",    # sample start/end and chop editor
    "bb430_render_mixer",
    "bb430_render_drum",
    "bb430_render_synth",
    "bb903_lcd_ready",      # non-blocking DMA ownership
    "bb903_render_strip",   # dispatcher still uses full UI set
)

TOKEN = re.compile(
    r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"'
    r"|\'(?:\\.|[^\'\\])*\'|[{}]",
    re.MULTILINE,
)


def function_source(source: str, name: str) -> str:
    """Extract a complete C function, skipping strings/comments and prototypes."""
    if not re.fullmatch(r"[a-zA-Z_]\w*", name):
        raise builder.Stop("STOP LED/LCD audit: invalid function name")
    pattern = re.compile(
        r"(?m)^static[^\n]*\b" + re.escape(name) +
        r"\s*\([^;\n]*\)\s*\{"
    )
    matches = list(pattern.finditer(source))
    if len(matches) != 1:
        raise builder.Stop("STOP LED/LCD audit: expected one function body: "+name)
    start = matches[0].start()
    opening = matches[0].end() - 1
    depth = 0
    for token in TOKEN.finditer(source, opening):
        if token.group() == "{":
            depth += 1
        elif token.group() == "}":
            depth -= 1
            if depth == 0:
                return source[start:token.end()]
    raise builder.Stop("STOP LED/LCD audit: unterminated function "+name)


def verify_protected(baseline: str, candidate: str, which: str):
    """No source transformations may change input, audio, seq or wave logic."""
    changed = []
    for name in PROTECTED:
        if function_source(baseline, name) != function_source(candidate, name):
            changed.append(name)
    if changed:
        raise builder.Stop("STOP LED/LCD audit: "+which+
                           " modified protected functions: "+", ".join(changed))
    if candidate.count("b126_usb_service()") != baseline.count("b126_usb_service()"):
        raise builder.Stop("STOP LED/LCD audit: USB sound writer dispatch changed")
    if candidate.count("b124_drum_boot_mount()") != baseline.count("b124_drum_boot_mount()"):
        raise builder.Stop("STOP LED/LCD audit: drum bank mount changed")
    if which == "theme":
        if "#define BB903_STRIP_H 24u" not in candidate:
            raise builder.Stop("STOP LED/LCD audit: theme changed LCD buffer height")
    else:
        for word in (
            "#define BB903_STRIP_H 16u",
            "#define BB903_STRIPS 15u",
            "bb136_map_dirty(mask)",
            "BB136_WAVE_PHYSICAL_MASK",
            "BB136_STATUS_PHYSICAL_MASK",
            "if(sy==(BB903_STRIPS-1u)*BB903_STRIP_H){",
        ):
            if word not in candidate:
                raise builder.Stop("STOP LED/LCD audit: missing safe LCD remap "+word)
        # FM peak footer ends at row 227, across physical strips 13 and 14.
        if "if(sy==9u*BB903_STRIP_H){" in candidate:
            raise builder.Stop("STOP LED/LCD audit: stale FM peak footer ACK")
    return len(PROTECTED)


def led_dwell_us(scan_period_us: int) -> int:
    """Exact FM816 *adaptive PWM duty* formula for hypothetical periods."""
    if type(scan_period_us) is not int or scan_period_us <= 0:
        raise ValueError("Synthetic LED scan period must be a positive integer")
    measured = min(max(scan_period_us, 200), 5000)
    return max(32, min(72, (measured*40 + 425)//850))


def led_model(periods=(850, 2000, 5000, 10000)):
    """Illustrative scan-duty ratios, NOT measurements from physical FM-1."""
    return [{
        "hypothetical_scan_period_us": period,
        "adaptive_column_dwell_us": led_dwell_us(period),
        "modelled_duty_percent": round(100.0 * led_dwell_us(period)/period, 3),
    } for period in periods]


def audit():
    # This will verify SHA and linked native review provenance, and will not
    # generate outputs or attempt to connect to USB, NOR or the FM-1.
    meta, baseline = builder.validated_baseline()
    result = {
        "identity":meta["firmware_identity"],
        "source":"verified locally linked FM816 source and review report",
        "review_only":True,"device_access":False,"flash_approved":False,
        "variants":{},
        "led_scan_model_not_hardware_measurement":led_model(),
    }
    for which in builder.VARIANTS:
        candidate = builder.variant_source(baseline, which)
        result["variants"][which] = {
            "protected_functions_byte_exact":verify_protected(baseline,candidate,which),
            "led_scan_code_changed":False,
            "lcd_strip_height_rows":24 if which=="theme" else 16,
            "lcd_full_screen_transfers":10 if which=="theme" else 15,
            "physical_led_brightness_verified":False
        }
    return result


def main():
    try:
        report=audit()
        print("PASS: FM816 MPC LED/LCD scheduling source audit — READ ONLY")
        for variant,info in report["variants"].items():
            print("%s: %d protected functions byte-exact, %d LCD strips" %
                  (variant,info["protected_functions_byte_exact"],
                   info["lcd_full_screen_transfers"]))
        for row in report["led_scan_model_not_hardware_measurement"]:
            print("HYPOTHETICAL LED scan period %d us -> %d us lit (%s%% duty)" %
                  (row["hypothetical_scan_period_us"],
                   row["adaptive_column_dwell_us"],
                   row["modelled_duty_percent"]))
        print("Shared foreground scheduling can change LED duty; driver/pin"
              " sharing and actual hardware flicker remain UNVERIFIED.")
        print("NO MIDI / NO USB / NO NOR / NO FIRMWARE LINK / NO FLASH")
        return 0
    except (builder.Stop,OSError,RuntimeError,ValueError,ImportError,KeyError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
