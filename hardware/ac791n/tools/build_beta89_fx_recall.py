#!/usr/bin/env python3
"""FM-1_782 review-only FX-complete BBP1 builder; FIX1.

Apply the exact Stage D patch DURING materialisation (after 7.2.1 copies its
pinned source, before 8.6+ and 8.8+ inherit and link it).  The old build_app
hook was too late/incorrect: it produced a version-only image.  Fail closed on
any missing marker, changed source, missing report or incomplete ZIP.  Never
connect to a device, write NOR, or flash firmware.
"""
from __future__ import annotations
import hashlib, os, zipfile
from pathlib import Path
import build_beta882_tail_tune as parent
import build_beta721_musical_sync as musical
import beta89_fx_recall_controls as ctrl
from beta71_stage_d_finalize import inspect

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / 'hardware/ac791n/build'
GEN = musical.GENERATED
TARGET = ctrl.TARGET
OUT = BUILD / 'FM1_BBoy_Beta89_FXRecall_FM-1_782_REVIEW_ONLY.fwsc'
REPORT = BUILD / 'Beta89_FXRecall_Build_Report.txt'
PREFLIGHT = BUILD / 'Beta89_FXRecall_Preflight.txt'
BUNDLE = BUILD / 'Beta89_FXRecall_Review_Bundle.zip'


def make_fx_regen(original_regen, include: Path, called: list[int]):
    """Pin the sole post-copy, pre-compile Stage D include transformation."""
    def fx_regen():
        called[0] += 1
        if called[0] != 1:
            raise RuntimeError('STOP: unexpected number of FX source regeneration calls')
        hashes = original_regen()  # Copies exact protected Stage D from PROJECT.
        if not include.is_file():
            raise RuntimeError('STOP: Stage D include not generated')
        original = include.read_text()
        updated = ctrl.patch(original)  # SHA-pinned, six exact anchors.
        if ctrl.shadow(updated) != original:
            raise RuntimeError('STOP: FM-1_782 source not fully reversible')
        include.write_text(updated)
        if ctrl.sha(include.read_text()) != ctrl.TARGET_SHA:
            raise RuntimeError('STOP: written FX include hash mismatch')
        hashes['bb71_stage_d.c'] = hashlib.sha256(include.read_bytes()).hexdigest()
        return hashes
    return fx_regen


def validate_linked(include: Path, image: bytes):
    if ctrl.sha(include.read_text()) != ctrl.TARGET_SHA:
        raise RuntimeError('STOP: linked Stage D source not FX-complete')
    main = GEN / 'bboy_beta43.c'
    if ctrl.sha(main.read_text()) != ctrl.DSP_MAIN_SHA:
        raise RuntimeError('STOP: inherited FM-1_781 DSP code changed')
    _, _, _, _, app = inspect(image, TARGET)
    if app.count(TARGET.encode()) != 2:
        raise RuntimeError('STOP: FM-1_782 firmware identities incorrect')
    if app.count(ctrl.MARKER.encode()) != 1:
        raise RuntimeError('STOP: FX snapshot marker absent/duplicated IN LINKED APP (version-only build)')
    for mark in (b'BBOY RAM MUSICAL STATE 71 STAGE D',
                 b'BBOY COMPLETE MUSICAL ARP 721',
                 b'BB882 FIVE SECOND TAIL FADE 781',
                 b'BB881 WET OUTPUT DECLICK 780',
                 b'BB87 DUAL COMP 773'):
        if app.count(mark) != 1:
            raise RuntimeError('STOP: required inherited linked marker missing: '+mark.decode())
    return len(app)


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    include = GEN / 'bb71_stage_d.c'
    original_regen = musical.regen
    original_target = parent.TARGET
    called = [0]
    saved = {k: getattr(parent, k) for k in ('CANDIDATE','REPORT','PREFLIGHT','BUNDLE')}
    for p in (OUT, REPORT, PREFLIGHT, BUNDLE):
        p.unlink(missing_ok=True)
    musical.regen = make_fx_regen(original_regen, include, called)
    parent.TARGET = TARGET
    for k, val in (('CANDIDATE', OUT),('REPORT', REPORT),
                   ('PREFLIGHT', PREFLIGHT),('BUNDLE', BUNDLE)):
        setattr(parent, k, val)
    try:
        # The old Beta86 wrapper captures musical.regen and calls it during
        # its own regeneration function; this is before compiler/linker reads
        # bb71_stage_d.c. Never hook SEED['build_app'] after regeneration.
        parent.main()
        if called[0] != 1:
            raise RuntimeError('STOP: FX materialisation hook never reached compiler')
        if not all(p.is_file() for p in (OUT, REPORT, PREFLIGHT, BUNDLE)):
            raise RuntimeError('STOP: incomplete FM-1_782 review outputs')
        firmware = OUT.read_bytes()
        validate_linked(include, firmware)
        if 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in PREFLIGHT.read_text():
            raise RuntimeError('STOP: inherited boot preflight did not pass')
        inherited_report = REPORT.read_text()
        REPORT.write_text('\n'.join([
            'FM-1 B-BOY BETA 8.9 / FM-1_782 — FX-COMPLETE RAM PROJECT RECALL — REVIEW ONLY',
            'NO INSTALLATION BEFORE INDEPENDENT BINARY/LINKED-RAM/AUDIO AUDITS.',
            'FX injection point: musical.regen -> protected include copy -> pinned patch -> compile',
            'FX materialisation calls: 1',
            'Generated FM-1_781 main source SHA256: '+ctrl.DSP_MAIN_SHA,
            'Generated FX Stage D include SHA256: '+ctrl.TARGET_SHA,
            'Original Stage D include SHA256: '+ctrl.PARENT_SHA,
            'Firmware SHA256: '+hashlib.sha256(firmware).hexdigest(),
            'Firmware product: '+TARGET,
            'LINKED BB89 FX MARKER: PASS (exactly once)',
            'BBP1 v1 still eight sections; tag 5 mixer length 36 legacy / 78 current.',
            'FX recall validates before applying song, clears prior DSP transients.',
            'Delay remains 5-second tail/78% feedback/2560-byte ring/de-click.',
            'ROM bank, other USB commands, protected NOR and recovery unchanged by design.',
            'Companion still has old firmware identity allowlist: DO NOT SYNC YET.',
            '', inherited_report,
        ])+'\n')
        temp = BUNDLE.with_suffix('.repack')
        try:
            with zipfile.ZipFile(BUNDLE, 'r') as src, zipfile.ZipFile(temp, 'w', zipfile.ZIP_DEFLATED) as dest:
                names = set()
                for entry in src.infolist():
                    names.add(entry.filename)
                    data = (REPORT.read_bytes() if entry.filename == REPORT.name else
                            include.read_bytes() if entry.filename == include.name else
                            src.read(entry.filename))
                    dest.writestr(entry.filename, data)
                for path in (Path(__file__), Path(ctrl.__file__)):
                    if path.name not in names:
                        dest.write(path, path.name)
            os.replace(temp, BUNDLE)
        finally:
            temp.unlink(missing_ok=True)
        # VERIFY THE PUBLISHED BUNDLE TOO (not just filesystem artifacts).
        with zipfile.ZipFile(BUNDLE, 'r') as final:
            if final.testzip() is not None:
                raise RuntimeError('STOP: corrupt review archive')
            if final.read(include.name) != include.read_bytes():
                raise RuntimeError('STOP: stale FX include in final ZIP')
            if hashlib.sha256(final.read(OUT.name)).digest() != hashlib.sha256(firmware).digest():
                raise RuntimeError('STOP: stale firmware in final ZIP')
            if 'LINKED BB89 FX MARKER: PASS' not in final.read(REPORT.name).decode():
                raise RuntimeError('STOP: stale audit report in final ZIP')
        print('REVIEW ONLY: FX-COMPLETE FM-1_782. DO NOT INSTALL BEFORE INDEPENDENT AUDIT.')
        print('Linked FX marker: EXACTLY ONE — PASS')
        print('UPLOAD:', BUNDLE)
    except BaseException:
        # Never leave another plausible-looking version-only review ZIP.
        for path in (OUT, REPORT, PREFLIGHT, BUNDLE):
            path.unlink(missing_ok=True)
        raise
    finally:
        musical.regen = original_regen
        parent.TARGET = original_target
        for key, value in saved.items():
            setattr(parent, key, value)


if __name__ == '__main__':
    main()
