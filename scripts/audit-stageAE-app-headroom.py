#!/usr/bin/env python3
"""Local, read-only footprint profile of audited FM-1_791 Stage AC bundle.

Never modifies the firmware, symbol table, project files, or device.
"""
from pathlib import Path
import re, zipfile, hashlib, sys
ROOT=Path(__file__).resolve().parents[1]
BUNDLE=ROOT/'hardware/ac791n/build/Beta903_FM791_BBX1_Receiver_Review_Bundle.zip'
TARGET='FM1_BBoy_Beta903_FM-1_791_BBX1_RX_REVIEW_ONLY.fwsc'
PIN='6164dbd4eef26541cbab37d25db4abfe9e788bb297230d7eb35a2af404a23502'
SLOT=0x8dfbc
RESERVE=16384
SOURCE='bboy_beta43.c'
BIN='bboy_beta43.bin'
def main():
    if not BUNDLE.is_file():
        print('STOP: FM-1_791 reviewed build bundle is missing:',BUNDLE)
        return 2
    with zipfile.ZipFile(BUNDLE) as z:
        if z.testzip() is not None:
            print('STOP: bundle is corrupt');return 2
        raw=z.read(TARGET)
        if hashlib.sha256(raw).hexdigest()!=PIN:
            print('STOP: firmware fingerprint differs from independently audited FM-1_791');return 2
        src=z.read(SOURCE).decode('utf-8')
        app=z.read(BIN)
    if b'BBX1RX791' not in app:
        print('STOP: reviewed firmware is missing BBX1 receiver marker');return 2
    spare=SLOT-len(app)
    markers=re.findall(r'static\s+(?:const\s+)?char\s+\w*(?:MARKER|marker|MARK)\w*\[\]\s*__attribute__\(\(used\)\)\s*=\s*"([^"]+)"',src)
    found=[m for m in markers if m.encode() in app]
    if len(found)!=len(markers):
        print('STOP: not all source markers are present in the linked app');return 2
    print('STAGE AE — FM-1_791 READ-ONLY APP SPACE AUDIT')
    print('Verified FWSC SHA256:',PIN)
    print(f'App: {len(app):,} bytes / {SLOT:,} byte stock slot')
    print(f'Remaining: {spare:,} bytes; protected reserve: {RESERVE:,} bytes')
    print(f'Headroom above reserve: {spare-RESERVE:,} bytes')
    print(f'Forced diagnostic strings: {len(found)} markers, {sum(len(x)+1 for x in found):,} bytes linked')
    print('CAVEAT: diagnostic-string bytes are a theoretical upper bound, NOT safe reclaimable space.')
    print('Most existing build gates require exact markers. Do not strip them without audited reverse gates.')
    print('CONCLUSION: >12 bytes of new linkable code requires a measured optimisation first.')
    print('No firmware generated; no flash or MIDI operations.')
    return 0 if spare>=RESERVE else 3
if __name__=='__main__':sys.exit(main())
