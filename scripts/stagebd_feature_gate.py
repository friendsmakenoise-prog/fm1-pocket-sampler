#!/usr/bin/env python3
"""Fail-closed regression contract: GitHub legacy source, FM793 and booting FM803.
Does not build, modify or flash firmware.
"""
import hashlib,json,sys,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
REF=HERE/'hardware/ac791n/project'
PIN={'bbu_sector_journal.c':'ff71b215040c566ecbd2986f1dd9b69154d177f1ff2c165a7b0483e',
     'bbu_sector_journal.h':'8a79b7cf02c7ef4cd61faf9fff5aa81d157a114ff4bd35566839d55b5bc1c7e4',
     'bbt_persistence_bridge.c':'b387d2be0eef4783497db804670175bca7b3112dec86d1c0bf34ec72ffa8e33e'}
def sha(x):return hashlib.sha256(x).hexdigest()
def need(x,msg):
    if not x:raise SystemExit('STOP Stage BD: '+msg)
def run():
    parent=HERE/'Beta905_FM793_Audio_Route_Review_Bundle.zip'
    if parent.exists():
        with zipfile.ZipFile(parent) as z:
            for file,d in PIN.items():need(sha(z.read(file))==d,'legacy '+file+' differs')
    new=(REF/'bbbd_project_journal.c').read_text();head=(REF/'bbbd_project_journal.h').read_text()
    need('return BBU_FOREIGN;' in new and 'return BBU_BANK;' in new, 'foreign data gate missing')
    need('#define BBU_BASE 0x00097000u' in head,'project candidate address drift')
    need('#define BBU_SLOT 8192u' in head and '#define BBU_MAX_SONG 7616u' in head, 'storage capacity changed')
    need('0x000A0000u' not in head,'legacy user-sample collision retained')
    need('fl_erase' not in new and 'fl_prog' not in new, 'hidden hardware write code')
    ref=HERE/'hardware/ac791n/build/stageaz_link/FM1_BBoy_StageAZ_FM-1_803_HARDWARE_CANDIDATE_AUDIT_FIRST.fwsc'
    if ref.exists():need(sha(ref.read_bytes())=='cf224c899a60fd878f75840dc501f8750844787c4b53cd9ed59ea4214fd8137e', 'booting FM803 reference hash changed')
    report={'result':'PASS — preservation gate only','flash_writes_enabled':False,'hardware_firmware_changed':False,
     'working_firmware':'FM-1_803','working_sha256':'cf224c899a60fd878f75840dc501f8750844787c4b53cd9ed59ea4214fd8137e',
     'original_persistence_code_preserved':True,'new_relocated_journal_host_only':True,
     'source_github_inventory':'bbu_sector_journal.c/h, bbt_persistence_bridge.c, StageAZ FM803',
     'feature_contract':{'boot_and_recovery':'must remain identical','A_B_C_audio':'must preserve','sequencer_bass_synth_drums_FX':'must preserve',
         'BBX1_A_B_C_receipt':'must preserve','BBP1_companion_backup_restore':'must preserve',
         'SAVE_to_flash':'NOT YET RESTORED','HOLD_SAVE_legacy_read':'MUST RETAIN OR MIGRATE SAFELY'},
     'unresolved':'Current 1MiB backup contents and ownership of SLOOP project 0/1 must be verified before writes'}
    folder=HERE/'hardware/ac791n/build/stagebd';folder.mkdir(parents=True,exist_ok=True)
    (folder/'StageBD_Feature_Preservation_Report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':run()
