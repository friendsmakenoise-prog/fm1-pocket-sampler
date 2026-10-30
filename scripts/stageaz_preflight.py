#!/usr/bin/env python3
"""Report recovery prerequisites for a prospective controlled FM803 flash.

Non-interactive, no hardware or updater access. A report cannot independently
prove a physical recovery path or approve an install.
"""
from pathlib import Path
import argparse,hashlib,json
import stageaz_fwsc as f
import stageaz_build as b

def sha(p:Path):
 h=hashlib.sha256()
 with p.open('rb') as handle:
  for chunk in iter(lambda:handle.read(65536),b''):h.update(chunk)
 return h.hexdigest()

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'));a=p.parse_args()
 root=a.repo.resolve();out=root/'hardware/ac791n/build/stageaz_link';out.mkdir(parents=True,exist_ok=True)
 base=root/'hardware/ac791n/reference/FM793_verified_image.fwsc'
 candidate=out/'FM1_BBoy_StageAZ_FM-1_803_HARDWARE_CANDIDATE_AUDIT_FIRST.fwsc'
 assert base.is_file() and sha(base)==b.REF_FW_SHA,'no authentic M-UPGRADE recovery firmware'
 assert candidate.is_file(),'Mac candidate firmware not packaged'
 report=json.loads((out/'StageAZ_Package_Report.json').read_text())
 assert report['candidate_sha256']==sha(candidate),'packaged firmware hash mismatch'
 _,r=f.parse(candidate.read_bytes(),'FM-1_803')
 path=Path.home()/'Documents/FM1 B-Boy/Full Flash Backup'
 backups=[]
 for name in ('flash-read-1.bin','flash-read-2.bin'):
  file=path/name
  backups.append({'path':str(file),'present':file.is_file(),
   'bytes':file.stat().st_size if file.is_file() else None,
   'sha256':sha(file) if file.is_file() else None})
 result={'candidate_sha256':sha(candidate),'known_booting_recovery_sha256':sha(base),
  'recovery_firmware_included_with_source':True,
  'full_flash_backups':backups,
  'full_flash_backup_pair_present_and_1MiB':all(v['present'] and v['bytes']==1048576 for v in backups),
  'recovery_method':'M-UPGRADE / previously demonstrated by owner; not tested by this script',
  'installation_status':'REQUIRES INDEPENDENT FWSC AUDIT AND OWNER CONTROLLED TRIAL',
  'safe_to_flash_automatically':False,
  'must_verify_before_trial':['unplug DAW/other USB MIDI clients','back up live project through Companion',
    'confirm M-UPGRADE recovery path and known-good FM793 available','record exact FM803 SHA before install',
    'do not install any FM794-FM802 partitioned review candidates']}
 (out/'StageAZ_Hardware_Preflight.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()
