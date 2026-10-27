#!/usr/bin/env python3
"""Read-only lossless compression report for a B-Boy BBP1 or .bboyproj file.

No device, network access, firmware updates or file mutation. A .bboyproj is a
ZIP containing song.bbp1 plus optional embedded audio; only song.bbp1 is read.
Uses the same native C BBP2 codec that can be compiled into AC791N firmware.
"""
import argparse
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
TOOL = HERE / 'hardware/ac791n/build/stageR/bbp2_filetool'


def run(codec: str, record: bytes) -> bytes:
    result = subprocess.run([str(TOOL), codec], input=record, capture_output=True)
    if result.returncode:
        raise ValueError(f'Native codec rejected input ({result.returncode}): '
                         + result.stderr.decode('utf8', 'replace').strip())
    return result.stdout


def inspect(path: Path) -> str:
    if path.suffix.lower() == '.bboyproj':
        with zipfile.ZipFile(path) as z:
            members = [i for i in z.infolist() if i.filename == 'song.bbp1']
            if len(members) != 1 or members[0].file_size > 7616:
                raise ValueError('Expected exactly one bounded song.bbp1 in .bboyproj')
            record = z.read(members[0])
    else:
        if path.stat().st_size > 7616:
            raise ValueError('BBP1 record exceeds the 7616-byte transport cap')
        record = path.read_bytes()
    if record[:4] != b'BBP1':
        raise ValueError('Not a BBP1 project record')
    compact = run('pack', record)
    selected = run('best', record)
    restored = run('unpack', selected)
    if restored != record:
        raise ValueError('STOP: lossless compatibility check FAILED')
    n, m = len(record), len(selected)
    return '\n'.join((
        f'Project: {path.name}',
        f'BBP1 bytes: {n}',
        f'BBP2 candidate: {len(compact)}',
        f'Chosen storage record: {m} ({selected[:4].decode("ascii")})',
        f'Bytes saved: {n-m} ({(1-m/n)*100:.1f}%)',
        f'BBP1 SHA256 (original = restored): {hashlib.sha256(record).hexdigest()}',
        'Result: PASS — byte-for-byte restoration; no audio copied or changed',
    ))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project', type=Path, action='append', default=[],
                    help='Existing .bboyproj or song.bbp1; repeat to compare projects')
    args = ap.parse_args()
    if not TOOL.is_file():
        raise SystemExit('STOP: build codec first: bash scripts/run-stageR-bbp2-macos.sh')
    if not args.project:
        print('Stage R BBP2 codec ready. Supply --project /path/to/existing.bboyproj')
        print('The .bboyproj archive is read only. Embedded sample/audio files are NOT extracted.')
        print('Native synthetic benchmark figures are in hardware/ac791n/build/stageR/StageR_BBP2_Test_Report.txt')
        return 0
    for path in args.project:
        print(inspect(path.expanduser().resolve()))
        print('')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        raise SystemExit('STOP: ' + str(exc))
