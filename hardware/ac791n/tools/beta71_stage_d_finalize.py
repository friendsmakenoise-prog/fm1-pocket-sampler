"""Prepare Beta71 Stage D FLASH-REVIEW-ONLY FWSC from compiled RAM-test app.

No USB/device access. Pinned stock/firmware geometry, 997 custom bank,
exact compiled ROM assets, identities, protected file and app checksums.
An independent binary audit is STILL REQUIRED before hardware flash.
"""
from __future__ import annotations
import hashlib,struct,sys
from pathlib import Path
import beta71_fwsc_format as fw
import beta71_stage_d_controls as ctl

SOURCE_ID='FM-1_994'
TARGET_ID='FM-1_999'
ORIGINAL_SAMPLES_SHA='56f27a50497163f78d599dc46afe6688e5664bc9fb89db2aa6e697ab8e1cb99f'
OFFSETS=fw.OFFSETS  # Linked original FM-1_994 ROM positions, NOT the 998 reference positions.
# Pinned by independent Stage C audit: 998 has the same audio data after
# source-link relocation by +2040 bytes. Must not reuse 997 positions.
REFERENCE_998_OFFSETS={'A':0x457ff,'B':0x583ff,'C':0x6afff}


# Verified against the independently audited, hardware-tested Beta699 FWSC
# SHA256 d26b721bfce0afc13691777df28205ef22d5dec1c89637e857ea853b6240c15a.
# A 64-byte interior window is used only to propose a candidate offset;
# the FULL 76,800-byte ROM sample must then match its pinned SHA256.
LEGACY_SAMPLE_SIGNATURES = {
    'A': (1024, bytes.fromhex('cecbb3c266bcd765f5b9cc40bf625c67c6bb59e4c62cb7cb3e52cb473856ce5ebe3b31db5756dc3c415ad94d5fcd472ec9455fc4bb4640cacdeee4b757c1b6d3'), '3c1ef9cb0344e294b2c756ed7a797e6504ff55da5996e30dc02638b9a141c932'),
    'B': (1024, bytes.fromhex('4f4f65dbd0df553f393a3f49483c312d2d35465b4c362a262a39fcc8db3e2c272a3867cede4b3a394477d1d863516dc3b1acafc15d4656c4afa9aab0c0def5d5'), '3689eeac2e01b072b95918ecf7de8db85a65ff8bf135f9199abf7cdcdc7bc958'),
    'C': (1024, bytes.fromhex('7e7dfcf9f2f7f57ff7f7fafdfbf9f5f2f8fdf7fffefafaf7fcf9faf5f8fcfdfefdfd7d7d7e7dfcfcfbf9fefbfaf8fe7d7e787a787a7e7b7672727275797e7a75'), '9d6cba1f3b7bf3e7b296bd259acc207870a4948c9f64e01d5f8f6d7dff0dbc59'),
}

def locate_legacy_bank(app: bytes)->dict[str,int]:
    """Fail closed unless each original ROM asset is uniquely authenticated.

    Adding save code changes linked ROM positions, so the historical absolute
    offsets are no longer a safe way of locating the compiled legacy bank.
    Search by unique original sample data and verify the *entire* asset hash.
    This function never modifies the app.
    """
    positions={}
    for channel in fw.NAMES:
        inside, signature, pinned_sha=LEGACY_SAMPLE_SIGNATURES[channel]
        first=app.find(signature)
        require(first>=0, 'original ROM '+channel+' fingerprint absent; no safe rebank')
        require(app.find(signature,first+1)<0,
                'original ROM '+channel+' fingerprint ambiguous; no safe rebank')
        start=first-inside
        require(start>=0 and start+fw.SAMPLE_SIZE<=len(app),
                'original ROM '+channel+' address outside app slot')
        require(sha(app[start:start+fw.SAMPLE_SIZE])==pinned_sha,
                'original ROM '+channel+' whole-bank digest differs; no safe rebank')
        # Restrict relocation relative to the independently audited FM-1_994.
        # A larger change needs a new linker/layout audit, not an auto-rebank.
        require(abs(start-OFFSETS[channel])<=0x10000,
                'ROM '+channel+' relocated more than 64 KiB; manual audit needed')
        positions[channel]=start
    # Samples were contiguous in the audited firmware and should retain their
    # ordering/spacing even if the linker moves the whole bank for more code.
    a,b,c=(positions[ch] for ch in fw.NAMES)
    require(b==a+fw.SAMPLE_SIZE and c==b+fw.SAMPLE_SIZE,
            'ROM A/B/C are no longer contiguous; manual linker audit needed')
    require(len({a,b,c})==3,'overlapping ROM samples')
    require(sha(b''.join(app[positions[ch]:positions[ch]+fw.SAMPLE_SIZE]
                         for ch in fw.NAMES))==ORIGINAL_SAMPLES_SHA,
            'joined original ROM bank SHA mismatch')
    return positions


def sha(b):return hashlib.sha256(b).hexdigest()
def require(a,msg):
    if not a:raise ValueError('STOP: '+msg)

def inspect(raw,version):
    """Reuse strict geometry parser; caller verifies identities/checksums."""
    saved=fw.BASELINE_ID
    try:
        fw.BASELINE_ID=version
        logical=fw.unwrap(raw)
        entries,region,jlfs,app=fw.parse(logical)
        return logical,entries,region,jlfs,app
    finally:fw.BASELINE_ID=saved

def package(compiled_994:bytes,reference_997:bytes)->tuple[bytes,dict]:
    require(sha(reference_997)==ctl.PINNED_997_FW_SHA,'evidence firmware not exact hardware-confirmed 998')
    _,ref_entries,ref_area,ref_jlfs,ref_app=inspect(reference_997,'FM-1_998')
    logical,entries,region,jlfs,app=inspect(compiled_994,SOURCE_ID)
    require(app.count(SOURCE_ID.encode())==2,'compiled 994 labels missing')
    require(app.count(ctl.MARKER.encode())==1,'linked RAM SAVE marker missing')
    compiled_offsets=locate_legacy_bank(app)
    newbank=b''.join(ref_app[REFERENCE_998_OFFSETS[ch]:REFERENCE_998_OFFSETS[ch]+fw.SAMPLE_SIZE] for ch in fw.NAMES)
    require(sha(newbank)==ctl.BANK_997_SHA,'source bank mismatch 997 firmware evidence')
    require([x[0] for x in jlfs]==[x[0] for x in ref_jlfs],'JLFS owner list changed')
    for i in range(2,7):require(jlfs[i][5]==ref_jlfs[i][5],'protected JLFS owner '+jlfs[i][0]+' changed')
    require(entries.keys()==ref_entries.keys(),'outer payload set changed')
    for name in entries:
        if name!='flash.bin':
            require(entries[name]['data']==ref_entries[name]['data'],'protected outer payload '+name+' changed')
    require(entries['flash.bin']['data'][:fw.FLASH_START]==ref_entries['flash.bin']['data'][:fw.FLASH_START],'bootloader changed')
    # Only verified, relocated original ROM slots and two identity fields.
    newapp=bytearray(app)
    for i,ch in enumerate(fw.NAMES):
        pos=compiled_offsets[ch]
        newapp[pos:pos+fw.SAMPLE_SIZE]=newbank[i*fw.SAMPLE_SIZE:(i+1)*fw.SAMPLE_SIZE]
    require(newapp.count(SOURCE_ID.encode())==2,'source product name overwritten while rebanking')
    newapp[:]=newapp.replace(SOURCE_ID.encode(),TARGET_ID.encode())
    require(newapp.count(TARGET_ID.encode())==2 and SOURCE_ID.encode() not in newapp,'target identities invalid')
    region[fw.APP_START:fw.APP_START+fw.APP_SLOT]=newapp
    fw.update_row(region,32,fw.crc(region[fw.APP_START:fw.APP_START+fw.APP_SLOT]))
    fw.update_row(region,0,fw.crc(region[32:fw.AREA_LENGTH]))
    oldflash=entries['flash.bin']['data'];newflash=bytearray(oldflash)
    newflash[fw.FLASH_START:fw.FLASH_END]=fw.sfc(region)
    member=entries['flash.bin'];logical[member['offset']:member['offset']+len(newflash)]=newflash
    row=bytearray(member['row']);struct.pack_into('<H',row,4,fw.crc(newflash))
    logical[member['row_at']:member['row_at']+80]=fw.crypt(row)
    hd=bytearray(fw.crypt(logical[:64]));struct.pack_into('<H',hd,2,fw.crc(logical[64:64+8*80]));struct.pack_into('<H',hd,0,fw.crc(hd[2:]))
    logical[:64]=fw.crypt(hd)
    prev=fw.BASELINE_ID
    try:fw.BASELINE_ID=TARGET_ID;candidate=fw.wrap(bytes(logical))
    finally:fw.BASELINE_ID=prev
    _,out_entries,out_area,out_jlfs,out_app=inspect(candidate,TARGET_ID)
    require(out_app==bytes(newapp),'packaged app readback mismatch')
    require(sha(b''.join(out_app[compiled_offsets[ch]:compiled_offsets[ch]+fw.SAMPLE_SIZE] for ch in fw.NAMES))==ctl.BANK_997_SHA,'actual candidate bank readback mismatch')
    # Compiled app must be byte-identical outside the permitted audio arrays
    # and the two literal identity fields (checked after restoring both).
    reversed_app=bytearray(out_app.replace(TARGET_ID.encode(),SOURCE_ID.encode()))
    for ch in fw.NAMES:
        off=compiled_offsets[ch]
        reversed_app[off:off+fw.SAMPLE_SIZE]=app[off:off+fw.SAMPLE_SIZE]
    require(bytes(reversed_app)==app,'postlink protected executable bytes changed')
    require(out_app.count(ctl.MARKER.encode())==1,'new RAM SAVE code marker lost')
    require(out_entries.keys()==ref_entries.keys(),'output FWSC members changed')
    require(all(out_entries[n]['data']==ref_entries[n]['data'] for n in ref_entries if n!='flash.bin'),'protected files changed')
    require(out_entries['flash.bin']['data'][:fw.FLASH_START]==ref_entries['flash.bin']['data'][:fw.FLASH_START],'protected boot changed')
    for i in range(2,7):require(out_jlfs[i][5]==ref_jlfs[i][5],'output vendor descriptor changed')
    return candidate,{'sha256':sha(candidate),'size':len(candidate),'bank_sha256':sha(newbank),'ram_marker':ctl.MARKER,
        'identity':TARGET_ID,'reference_sha256':sha(reference_997),'compiled_sha256':sha(compiled_994),
        'compiled_offsets':{ch:hex(compiled_offsets[ch]) for ch in fw.NAMES},
        'compiled_offset_delta':compiled_offsets['A']-OFFSETS['A']}

if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser();p.add_argument('--compiled',required=True,type=Path);p.add_argument('--reference',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args();blob,info=package(a.compiled.read_bytes(),a.reference.read_bytes());a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(blob)
    print(json.dumps(info,indent=2))
