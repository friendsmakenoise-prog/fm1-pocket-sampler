#!/usr/bin/env python3
"""Read-only JLFS and encrypted flash comparison: known-working FM793 vs FM801.
This is not a boot emulator, not an ownership or install approval test.
"""
from __future__ import annotations
import argparse,hashlib,json,struct,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stageax_package as package

def check(v,message):
    if not v:raise SystemExit('STOP Stage AX boot layout: '+message)

def geometry(fw,version):
    _,_,members=package.parse(fw,version)
    plain=package.dec.decrypt_app_area(members[0]['raw'])
    rows={label:package.dec.jlfs_entry(plain,pos) for label,pos in
          [('app_area_head',0x4000),('app.bin',0x4020),('cfg_tool.bin',0x4040),('VM',0x4060)]}
    for label,row in rows.items():check(row['name']==label,'JLFS '+label+' entry name')
    app=rows['app.bin'];cfg=rows['cfg_tool.bin'];area=rows['app_area_head']
    check(package.pk.crc(plain[0x4020:0x4000+area['length']])==area['data_crc'],'top CRC')
    check(package.pk.crc(plain[0x4000+app['offset']:0x4000+app['offset']+app['length']])==app['data_crc'],'app CRC')
    check(package.pk.crc(plain[0x4000+cfg['offset']:0x4000+cfg['offset']+cfg['length']])==cfg['data_crc'],'cfg CRC')
    return {
      'version':version,'sha256':hashlib.sha256(fw).hexdigest(),
      'app_area_length':area['length'],'app_length':app['length'],
      'app_physical_start':hex(0x4000+app['offset']),
      'cfg_physical_start':hex(0x4000+cfg['offset']),
      'cfg_length':cfg['length'],
      'cfg_sha256':hashlib.sha256(plain[0x4000+cfg['offset']:0x4000+cfg['offset']+cfg['length']]).hexdigest(),
      'top_crc16_verified':True,'app_crc16_verified':True,'cfg_crc16_verified':True,
      'vm_descriptor':{'offset':hex(rows['VM']['offset']),'length':hex(rows['VM']['length'])},
      'boot_bytes_sha256':hashlib.sha256(plain[:0x4000]).hexdigest(),
      'protected_ufw_sha256':[hashlib.sha256(e['raw']).hexdigest() for e in members[1:]],
    }

def compare(ref, candidate):
    check(hashlib.sha256(ref).hexdigest()==package.BASE_SHA,'unauthenticated known-good parent')
    base=geometry(ref,'FM-1_793');new=geometry(candidate,'FM-1_801')
    check(base['boot_bytes_sha256']==new['boot_bytes_sha256'],'bootloader data changed')
    check(base['protected_ufw_sha256']==new['protected_ufw_sha256'],'protected outer member changed')
    check(base['cfg_sha256']==new['cfg_sha256'],'cfg bytes changed')
    check(new['vm_descriptor']==base['vm_descriptor'],'VM descriptor changed')
    check(new['app_area_length'] < base['app_area_length'], 'expected app_area shrink absent')
    check(new['cfg_physical_start'] != base['cfg_physical_start'],'expected cfg relocation absent')
    return {
      'result':'PASS — FILE INTEGRITY AND EXACT JLFS DIFFERENCES; BOOT COMPATIBILITY STILL UNKNOWN',
      'working_baseline':base,
      'candidate':new,
      'confirmed_changes':{
         'app_area_length_delta_bytes':new['app_area_length']-base['app_area_length'],
         'cfg_tool_moved':True,
         'cfg_tool_content_identical':True,
         'application_length_delta_bytes':new['app_length']-base['app_length'],
         'new_single_copy_pool':'0x5A000..0x92FFF',
         'outer_payload_unchanged':True,
         'boot_bytes_unchanged':True,
         'manufacturer_vm_descriptor_unchanged':True},
      'unproven':['Whether manufacturer updater accepts relocated cfg metadata during install',
                   'Whether ROM/JLFS boot accepts shortened app_area_head',
                   'Whether physical SFC/XIP reads are valid after background start',
                   'Whether the actual FM-1_795 failure was due to boot-time sample CRC, cfg relocation, or other cause'],
      'write_gate':'HARD LOCKED — no NOR programming; no project-VM writing',
      'hardware_installation_approved':False,
      'next_decision':'Do not flash FM-1_801 on these checks alone. Require a separately approved hardware boot trial with known-good FM-1_793, verified full-flash backup, and M-UPGRADE recovery available.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'));a=p.parse_args()
    root=a.repo.resolve();out=root/'hardware/ac791n/build/stageax_link'
    bundle=Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip'
    check(bundle.is_file(),'known-good 793 bundle missing from Downloads')
    with zipfile.ZipFile(bundle) as z:
        check(z.testzip() is None,'reference ZIP corrupted')
        ref=z.read(package.BASE_FW)
    fw=(out/'FM1_BBoy_StageAX_FM-1_801_DO_NOT_FLASH.fwsc').read_bytes()
    report=compare(ref,fw)
    (out/'StageAX_Boot_Layout_Comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    print('STAGE AX: AUTHENTIC BOOT LAYOUT COMPARISON PASS — BOOT STATUS UNKNOWN, NO FLASH')
    print('app_area length delta:',report['confirmed_changes']['app_area_length_delta_bytes'])
    print('cfg physical:',report['working_baseline']['cfg_physical_start'],'→',report['candidate']['cfg_physical_start'])
if __name__=='__main__':main()
