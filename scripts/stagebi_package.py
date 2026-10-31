#!/usr/bin/env python3
"""Rewrap audited Stage BI linker app in exact FM793 JLFS boot geometry.
NOT a flash approval. Emits review-only firmware, reports, and no updater call.
"""
from __future__ import annotations
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def package(root):
 sys.path[:0]=[str(root/'scripts')]
 import stagebe_package as pack
 import stagebe_build as be
 from stageaz_fwsc import sha
 out=root/'hardware/ac791n/build/stagebi_provisioner'
 app=(out/'StageBI_FM805_APP.bin').read_bytes()
 report=json.loads((out/'StageBI_Link_Report.json').read_text())
 if report['result']!='JIELI LINK PASS — PENDING FWSC BINARY AUDIT' or sha(app)!=report['app_sha256']:
  raise RuntimeError('STOP Stage BI: linked application report mismatch')
 parent=(root/'hardware/ac791n/reference/FM793_verified_image.fwsc').read_bytes()
 # Reuse exact known-booting JLFS image packager, not a new partition table.
 # 8 KiB temporary-stage reserve is explicitly selected because the original
 # 230,400-byte factory audio must also remain in the temporary provisioner.
 original_new,tail=pack.NEW,be.TAIL_MIN
 try:
  pack.NEW='FM-1_805';be.TAIL_MIN=8192
  candidate,details=pack.make(parent,app)
 finally:pack.NEW=original_new;be.TAIL_MIN=tail
 if details['identity']!='FM-1_805' or not details['original_A_B_C_audio_bit_exact_once_each']:
  raise RuntimeError('STOP Stage BI: original playable sounds did not survive')
 details.update(result='PASS EXACT BOOT GEOMETRY — REVIEW ONLY — NO HARDWARE APPROVAL',
    flash_write_enabled=True,flash_window='0x97000..0x9AFFF project SAVE; '
      '0xA0000..0xD8FFF initial sample provisioning, separate handlers',
    one_copy_active_swap_enabled=False,
    physical_installation_approved=False,
    trial_plan='Independent audit, recovery available; controlled boot, NOR upload/readback, '
               'then re-flash FM804 and verify sound-slot retention separately',
    fm804_project_save_preserved=True,
    original_audio_embedded_temporarily=True,
    no_permanent_factory_audio_policy='Stage BI is transitional; production one-copy app removes arrays')
 file=out/'FM1_BBoy_StageBI_FM-1_805_PROVISION_REVIEW_ONLY.fwsc'
 file.write_bytes(candidate)
 (out/'StageBI_Package_Report.json').write_text(json.dumps(details,indent=2)+'\n')
 print('REVIEW ONLY / DO NOT FLASH UNTIL INDEPENDENT AUDIT:',file)
 print(json.dumps(details,indent=2))

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,default=ROOT)
 a=ap.parse_args();package(a.repo.resolve())
if __name__=='__main__':main()
