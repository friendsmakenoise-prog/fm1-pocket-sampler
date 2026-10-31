#!/usr/bin/env python3
"""Non-destructive Stage BI Slot A preparation and BBX2 dry-run readiness check."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

EXPECTED = 76800

def check(args):
    root = Path(__file__).resolve().parents[1]
    folder = Path(args.output_folder).expanduser().resolve()
    print('Stage BI Slot A PRE-FLIGHT (NO DEVICE WRITES)')
    print('Output folder:', folder)
    if not folder.is_dir():
        print('STOP: Output folder does not exist. In Companion choose this folder explicitly.'); return 2
    try:
        with tempfile.NamedTemporaryFile(prefix='.fm1_stagebi_writecheck_', dir=str(folder), delete=True) as f:
            f.write(b'FM1 safe test'); f.flush(); os.fsync(f.fileno())
        print('PASS: Folder permits file creation')
    except OSError as exc:
        print('STOP: Folder write test failed:', exc); return 2
    audio = folder / 'A.ulaw'
    meta = folder / 'A.json'
    if not audio.is_file():
        print('STOP: A.ulaw missing. Choose this folder inside Companion, then Prepare selected slot A.')
        print('No device access or flash writes occurred.'); return 3
    data = audio.read_bytes()
    if len(data) != EXPECTED:
        print(f'STOP: A.ulaw size {len(data)} bytes, expected {EXPECTED}.'); return 4
    print('PASS: A.ulaw exactly 76,800 bytes')
    print('SHA256:', hashlib.sha256(data).hexdigest())
    if meta.is_file():
        try:
            content = json.loads(meta.read_text(encoding='utf-8'))
            if not isinstance(content, (dict, list)):
                raise ValueError('expected JSON object or array')
            print('PASS: A.json parses successfully')
        except (OSError, UnicodeError, ValueError) as exc:
            print('STOP: A.json is invalid:', exc); return 5
    else:
        print('NOTE: A.json not found. Audio dry-run can proceed, but review Companion preparation.')
    provisioner = root / 'scripts' / 'stagebi_provision_test.py'
    if not provisioner.is_file():
        print('STOP: Stage BI provisioner missing at', provisioner)
        print('This check is designed to be installed inside your FM-1 repository.'); return 6
    command = [sys.executable, str(provisioner), '--slot', 'A', '--audio', str(audio), '--dry-run']
    print('Running the repository Stage BI dry-run (NO MIDI/FLASH WRITES)...')
    result = subprocess.run(command, cwd=str(root), check=False)
    if result.returncode:
        print('STOP: Stage BI dry-run failed with exit status', result.returncode); return result.returncode
    print('PASS: Prepared Slot A and Stage BI dry-run are ready for REVIEW.')
    print('STOP HERE: This installer does not authorize a physical NOR write.')
    return 0

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-folder', default=str(Path.home()/'Documents'/'FM1 B-Boy'/'Prepared Samples'))
    sys.exit(check(p.parse_args()))
