#!/usr/bin/env python3
"""B282: read-only, source-guarded RAM/dependency comparison; never builds/flashes.

Results are *lower-bound memory feasibility*, not physical timing or audio proof.
Run from repo root. For machine-readable output: --json.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FREE = 3428            # B275 linked ELF, B276 rebased FM855 layout
RESERVE = 3072         # B281 safety floor
BATCH_3FM = 2696       # compiled b250_batch, includes 3 voice blocks and scratch
VOICE_STATE = 472      # one native MSFA voice
OUTPUT_FRAMES = 64     # per worker job
OUTPUT_SAMPLE_BYTES = 4
DRUM_SHADOW = 580      # B275 compiled drum snapshot
HALF_FRAMES = 256
HALF_US = 5805         # approximate at 44.1 kHz


def require_match(text: str, pattern: str, label: str) -> None:
    if not re.search(pattern, text):
        raise RuntimeError(f"STOP B282: source changed: {label}")


def verify_sources(root: Path) -> list[str]:
    files = {
        'render': 'hardware/ac791n/project/b250_render.h',
        'transport': 'hardware/ac791n/project/b251_transport.c',
        'drum': 'scripts/b275_source_edit.py',
        'policy': 'scripts/b265_live.c',
        'audit': 'docs/BETA275_DETACHED_DRUM_NATIVE_AUDIT.md',
    }
    texts = {label: (root / path).read_text() for label, path in files.items()}
    require_match(texts['render'], r'sizeof\(b250_batch\)\s*==\s*2696', 'three-voice batch')
    require_match(texts['render'], r'sizeof\(bb_msfa_voice_t\)\s*==\s*472', 'voice state')
    require_match(texts['transport'], r'JOB_TICKS\s+24000u', '1 ms provisional job ceiling')
    require_match(texts['transport'], r'HALF_TICKS\s+120000u', '5 ms provisional half cutoff')
    require_match(texts['drum'], r'sizeof\(b275_drum_job_t\)\s*==\s*580u', 'drum shadow')
    require_match(texts['drum'], r'b275_snapshot\(\)', 'drum snapshot/dispatch')
    require_match(texts['drum'], r'b275_worker\(\)', 'drum worker')
    require_match(texts['policy'], r'SINGLE / WORK', 'worker retirement label')
    require_match(texts['audit'], r'free SRAM through 0x01c20000\s*=\s*3428 B', 'linked RAM result')
    return list(files.values())


def compare() -> dict:
    # A: CPU1 six FM voices, CPU0 drums/samples/FX. A straight doubling of
    # remote voice entries is the *only* modelled memory change; this is not
    # a verdict on an optimized six-voice transport.
    fm_extra = 3 * (VOICE_STATE + OUTPUT_FRAMES * OUTPUT_SAMPLE_BYTES)
    a_free = FREE + DRUM_SHADOW - fm_extra
    # B: CPU0 all FM; CPU1 drums + A/B/C. Assumes removing the old 3-FM batch,
    # keeping its pre-existing drum shadow, and allocating 4 distinct 64-frame
    # 32-bit buses. New sampler snapshots, stack & DMA handling are NOT included.
    buses = 4 * OUTPUT_FRAMES * OUTPUT_SAMPLE_BYTES
    b_free_before_sampler_state = FREE + BATCH_3FM - buses
    # B0: earlier milestone, drums only. A physical pad edge must NOT trigger
    # retirement, and flash/IRQ safety must be established before A/B/C moves.
    b0_free = FREE + BATCH_3FM - OUTPUT_FRAMES * OUTPUT_SAMPLE_BYTES
    return {
        'status': 'OFFLINE SIZING ONLY - NOT HARDWARE OR REAL-TIME PROOF',
        'baseline': {'firmware': 'FM855 B277/B281', 'static_free_bytes': FREE,
                     'minimum_free_bytes': RESERVE, 'nominal_half_deadline_us': HALF_US,
                     'half_frames': HALF_FRAMES, 'worker_frames': OUTPUT_FRAMES,
                     'worker_job_ceiling_nominal_us': 1000,
                     'worker_half_ceiling_nominal_us': 5000},
        'candidate_A_cpu1_six_fm': {
            'cpu0': 'drums, A/B/C, bass, FX and final audio',
            'cpu1': 'all six FM voice renders',
            'additional_remote_batch_bytes': fm_extra,
            'removed_drum_shadow_bytes': DRUM_SHADOW,
            'estimated_static_free_bytes': a_free,
            'margin_above_reserve_bytes': a_free - RESERVE,
            'passes_reserve_on_naive_batch': a_free >= RESERVE,
            'unknowns': ['worker six-voice duration', 'optimized buffer/reuse design',
                         'cache/bus contention', 'control-state handoff'],
        },
        'candidate_B_cpu1_drums_and_abc': {
            'cpu0': 'six FM voices, bass, final FX and DMA',
            'cpu1': 'drum voices and three sampler buses',
            'removed_three_fm_batch_bytes': BATCH_3FM,
            'new_four_mono_bus_bytes': buses,
            'estimated_static_free_before_new_sampler_state_bytes': b_free_before_sampler_state,
            'margin_for_new_snapshots_and_overhead_bytes': b_free_before_sampler_state - RESERVE,
            'conditional_reserve_pass': b_free_before_sampler_state >= RESERVE,
            'unknowns': ['sampler state snapshot bytes', 'pad-edge timing and retirement',
                         'raw flash/XIP safety', 'per-track FX ordering',
                         'worker runtime and interrupt/stack demand'],
        },
        'candidate_B0_cpu1_drums_only': {
            'estimated_static_free_before_new_overhead_bytes': b0_free,
            'margin_above_reserve_before_new_overhead_bytes': b0_free - RESERVE,
            'purpose': 'isolate pad-trigger retirement without remote FM work',
        },
        'interpretation': {
            'ram_favors': 'B, conditionally (not linked or timed)',
            'measured_audio_winner': None,
            'next_gates': [
                'instrument FM855 SINGLE / WORK retirement cause at first pad edge',
                'source-equivalent pad-on/pad-off and retrigger tests',
                'native link both layouts, checking stack and reserve',
                'time CPU1 worst-case 64-frame jobs and CPU0 wait/total half on target',
                'compare equal songs, six voices, 4/16 drums, A/B/C and FX',
            ],
            'never_change_without_new_review': ['1ms/5ms timeouts', 'flash guards',
                                                 'device project contents', 'firmware identity'],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='Print full JSON report')
    parser.add_argument('--skip-source-guard', action='store_true',
                        help='Fixture unit tests only; never use for real repo assessment')
    args = parser.parse_args()
    sources = [] if args.skip_source_guard else verify_sources(ROOT)
    report = compare()
    report['source_guard_pass'] = not args.skip_source_guard
    report['source_paths_checked'] = sources
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print('PASS B282 OFFLINE SOURCE/MEMORY COMPARISON - REVIEW ONLY')
        for name in ('candidate_A_cpu1_six_fm', 'candidate_B_cpu1_drums_and_abc',
                     'candidate_B0_cpu1_drums_only'):
            x = report[name]
            free = x.get('estimated_static_free_bytes',
                         x.get('estimated_static_free_before_new_sampler_state_bytes',
                               x.get('estimated_static_free_before_new_overhead_bytes')))
            print(f'{name}: initial static free ~{free:,} B; reserve margin {free - RESERVE:+,} B')
        print('NO WINNER on physical audio timing. No firmware, flash or audio was altered.')


if __name__ == '__main__':
    main()
