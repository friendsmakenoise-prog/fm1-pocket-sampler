#!/usr/bin/env python3
"""Strict factory-free FM808 packager, preserving exact original JLFS boot geometry.

No device access. All three firmware-embedded factory banks must be absent.
Plaintext app section is deliberately padded with FF as in FM807, with no
factory audio copied back at post-link (unlike Stage BE/BK8 packagers).
"""
from __future__ import annotations
import sys
from pathlib import Path

def make(root:Path,parent:bytes,linked:bytes):
    sys.path.insert(0,str(root/'scripts'))
    import stageaz_fwsc as f
    import stagebe_package as legacy
    import stagebe_build as be
    from stageaz_verify_audio import audio_by_name
    def gate(ok,reason):f.require(ok,'BK9 factory-free package: '+reason)
    gate(f.sha(parent)==be.REF_FW_SHA,'original FM793 boot reference drift')
    logical,items=f.parse(parent,'FM-1_793')
    old=f.decrypt_flash(items[0]['raw'])
    rows=legacy.section_rows(old)
    gate(rows['area']['length']==legacy.AREA_LEN,'legacy app_area layout changed')
    gate(rows['app']['offset']==legacy.APP-0x4000 and rows['app']['length']==legacy.APP_LEN,'app file placement drift')
    gate(rows['cfg']['offset']==legacy.CFG-0x4000 and rows['cfg']['length']==legacy.CFG_LEN,'cfg placement drift')
    gate(rows['vm']['offset']==0x93000 and rows['vm']['length']==0x56000,'OEM VM descriptor drift')
    gate(len(linked)%4==0 and linked[:4]==bytes.fromhex('04818000'), 'linked app entry/align')
    gate(len(linked)<=legacy.APP_LEN-8192,'insufficient 8KiB linker reserve')
    gate(linked.count(b'FM-1_994')==2,'linked identity anchors changed')
    for mark in (b'STAGEBK9-FM808-FACTORY-FREE-ABC-NOR',be.PROTOCOL_MARK,be.PERSIST_MARK,
                 b'STAGEBI805-PROVISION-FIRST-ONLY-ABC-FACTORY-PLAYBACK-RETAINED'):
        gate(linked.count(mark)==1,'missing/duplicate firmware marker '+repr(mark))
    gate(b'STAGEBK8-FM807-XIP-ABC-HAL-MATCH' not in linked,
         'BK8 fallback component still linked')
    # Physically-flashed source audio in FM793 differs from SOURCE declarations.
    # Both versions must be absent before packaging (and after packing).
    arrays=audio_by_name(root/'hardware/ac791n/reference/FM793_verified_source.c')
    originals={}
    for slot,audio in arrays.items():
        offset,digest=legacy.CARRIED[slot]
        played=old[legacy.APP+offset:legacy.APP+offset+76800]
        gate(len(played)==76800 and f.sha(played)==digest,
             'authenticated factory played '+slot+' changed')
        originals[slot]=(audio,played)
        for payload in (audio,played):
            gate(linked.count(payload)==0,'factory audio still embedded in link '+slot)
    app=linked.replace(b'FM-1_994',b'FM-1_808')
    gate(app.count(b'FM-1_994')==0 and app.count(b'FM-1_808')>=2,
         'new identity not installed in app')
    app+=b'\xff'*(legacy.APP_LEN-len(app))
    new=bytearray(old)
    new[legacy.APP:legacy.APP+legacy.APP_LEN]=app
    f.set_jlfs_crc(new,0x4020,app)
    f.set_jlfs_crc(new,0x4000,new[0x4020:legacy.CFG+legacy.CFG_LEN])
    newrows=legacy.section_rows(new)
    for key in rows:
        gate(all(rows[key][k]==newrows[key][k] for k in ('name','offset','length','attr')),
             'JLFS metadata drift '+key)
    gate(new[:0x4000]==old[:0x4000],'bootloader changed')
    gate(new[legacy.CFG:]==old[legacy.CFG:],'CFG/VM/tail changed')
    gate(new[0x4004:0x4020]==old[0x4004:0x4020] and new[0x4024:legacy.APP]==old[0x4024:legacy.APP],
         'JLFS metadata changed beyond two CRC rows')
    gate(f.crc(new[legacy.APP:legacy.APP+legacy.APP_LEN])==newrows['app']['data_crc'],'app CRC bad')
    gate(f.crc(new[0x4020:legacy.CFG+legacy.CFG_LEN])==newrows['area']['data_crc'],'area CRC bad')
    out=f.rewrap(parent,logical,f.encrypt_flash(bytes(new)),'FM-1_808')
    _,decoded=f.parse(out,'FM-1_808')
    plain=f.decrypt_flash(decoded[0]['raw'])
    gate(plain==bytes(new),'flash decrypt/rewrap roundtrip changed')
    gate([r['raw'] for r in decoded[1:]]==[r['raw'] for r in items[1:]],
         'protected UFW member changed')
    allowed={0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023}
    gate(all(i in allowed or legacy.APP<=i<legacy.CFG
             for i,(a,b) in enumerate(zip(old,plain)) if a!=b),
         'flash mutation outside app and JLFS header CRCs')
    for slot,(source,played) in originals.items():
        gate(app.count(source)==0 and app.count(played)==0,
             'factory bank survived in packed FM808 '+slot)
    report={
      'result':'PACKAGED REVIEW ONLY — FACTORY BANKS REMOVED',
      'identity':'FM-1_808',
      'parent_sha256':f.sha(parent),
      'candidate_sha256':f.sha(out),
      'app_bin_length_original_and_candidate':legacy.APP_LEN,
      'cfg_address_original_and_candidate':hex(legacy.CFG),
      'app_area_length_original_and_candidate':legacy.AREA_LEN,
      'OEM_vm_descriptor_original_and_candidate':rows['vm'],
      'protected_ufw_members_unchanged':True,
      'bootloader_bytes_unchanged':True,
      'factory_audio_all_three_absent':True,
      'no_post_link_factory_sample_carry':True,
      'factory_audio_source_bytes_removed':3*76800,
      'flash_changes':['app.bin contents','two JLFS header CRCs','UFW wrapper CRC and identity'],
      'repartitioned_sample_pool':False,
      'flash_writes_enabled':True,
      'flash_window':'0x97000..0x9AFFF projects; 0xA0000..0xD8FFF blank-only initial sample provision',
      'physical_installation_approved':False,
      'update_may_erase_custom_samples':True,
      'invalid_or_missing_sample':'SILENCE, no embedded fallback',
    }
    return out,report
