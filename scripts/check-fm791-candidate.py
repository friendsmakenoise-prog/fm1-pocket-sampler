#!/usr/bin/env python3
"""Offline exact-build fingerprint check. No device writes or USB communication."""
from pathlib import Path
import hashlib
P=Path('hardware/ac791n/build/FM1_BBoy_Beta903_FM-1_791_BBX1_RX_REVIEW_ONLY.fwsc')
SHA='6164dbd4eef26541cbab37d25db4abfe9e788bb297230d7eb35a2af404a23502'
if __name__=='__main__':
 if not P.is_file():raise SystemExit('STOP: FM-1_791 candidate missing: '+str(P))
 data=P.read_bytes();digest=hashlib.sha256(data).hexdigest()
 if digest!=SHA or len(data)!=699956:raise SystemExit('STOP: candidate differs from independently audited FM-1_791')
 print('PASS: exact audited FM-1_791 candidate; 699,956 bytes; SHA256 '+digest)
 print('READ-ONLY CHECK: firmware not installed and no USB data sent.')
