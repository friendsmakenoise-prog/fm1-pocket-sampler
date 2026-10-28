"""B-Boy Stage AG: verified, local phrase assets vault and NOR erase-geometry audit.

NO hardware, MIDI, NOR or firmware writer APIs. The sources are pinned linked
FM-1_791 / FM-1_792 REVIEW bundles, not arbitrary firmware files. GPL-3.0-only.
"""
from __future__ import annotations
import hashlib
import binascii
import json
import os
import struct
import tempfile
import zipfile
from pathlib import Path

RATE = 14400
FRAMES = 76800
FLASH_START = 0x4000
FLASH_END = 0x93000
APP_START = 0x120
APP_SLOT = 0x8DFBC
FLASH_APP_START = FLASH_START + APP_START
FLASH_ERASE_SECTOR = 4096
BANK_SHA = '98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62'
BUNDLES = {
    'FM-1_791': ('FM1_BBoy_Beta903_FM-1_791_BBX1_RX_REVIEW_ONLY.fwsc',
                 '6164dbd4eef26541cbab37d25db4abfe9e788bb297230d7eb35a2af404a23502'),
    'FM-1_792': ('FM1_BBoy_Beta904_FM-1_792_VoiceDedup_REVIEW_ONLY.fwsc',
                 '57e822c8b2ad472d6ae26b7771d3aefb2b6cb0748a000e9b9cd5b8397c52f5fe'),
}
SYMBOLS = {c: 'BB420_SOURCE_' + c for c in 'ABC'}
MAGIC = 'BBOY-PHRASE-VAULT-AG1'

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def require(test: bool, msg: str):
    if not test:
        raise ValueError('STOP: ' + msg)

def elf_rom_samples(elf: bytes) -> dict[str,bytes]:
    """Read ELF32/LE PT_LOAD file bytes using exact symbol values/sizes, no host readelf dependency."""
    require(len(elf)>=52 and elf[:4]==b'\x7fELF' and elf[4:6]==b'\x01\x01', 'expected linked ELF32 little-endian')
    shoff=struct.unpack_from('<I',elf,32)[0]
    shentsize,shnum=struct.unpack_from('<HH',elf,46)
    phoff=struct.unpack_from('<I',elf,28)[0]
    phentsize,phnum=struct.unpack_from('<HH',elf,42)
    require(shentsize>=40 and 0<shnum<200 and shoff+shentsize*shnum<=len(elf), 'ELF sections outside image')
    require(phentsize>=32 and 0<phnum<64 and phoff+phentsize*phnum<=len(elf), 'ELF program headers outside image')
    sections=[]
    for i in range(shnum):
        at=shoff+i*shentsize
        typ=struct.unpack_from('<I',elf,at+4)[0]
        off,size,link=struct.unpack_from('<III',elf,at+16)
        entsize=struct.unpack_from('<I',elf,at+36)[0]
        require(off+size<=len(elf) or typ==8, 'ELF section read out of bounds')
        sections.append((typ,off,size,link,entsize))
    sym={}
    for typ,off,size,link,entsize in sections:
        if typ!=2:continue
        require(entsize>=16 and size%entsize==0 and link<len(sections),'invalid ELF symtab')
        strtab=sections[link]
        require(strtab[0]==3,'ELF symtab link is not STRTAB')
        names=elf[strtab[1]:strtab[1]+strtab[2]]
        for at in range(off,off+size,entsize):
            name_off,addr,n=struct.unpack_from('<III',elf,at)
            if name_off>=len(names):continue
            end=names.find(b'\0',name_off)
            if end<0:continue
            name=names[name_off:end].decode('ascii',errors='ignore')
            if name in SYMBOLS.values():
                require(name not in sym,'duplicated ELF sample symbol '+name)
                sym[name]=(addr,n)
    require(set(sym)==set(SYMBOLS.values()), 'missing sample ELF symbols')
    segments=[]
    for i in range(phnum):
        off=phoff+i*phentsize
        typ,fileoff,virt,physical,filesz=struct.unpack_from('<IIIII',elf,off)
        if typ==1:segments.append((fileoff,virt,filesz))
    result={}
    for ch,name in SYMBOLS.items():
        addr,n=sym[name]
        require(n==FRAMES,f'{ch} sample size mismatch in ELF')
        chunks=[]
        for fileoff,virt,filesz in segments:
            if virt<=addr and addr+n<=virt+filesz and fileoff+addr-virt+n<=len(elf):
                chunks.append(elf[fileoff+addr-virt:fileoff+addr-virt+n])
        require(len(chunks)==1, 'ELF program load lookup ambiguous: '+name)
        result[ch]=chunks[0]
    return result

def _crc(raw:bytes)->int:
    return binascii.crc_hqx(raw,0)

def _crypt(raw:bytes,key:int=0xFFFF)->bytes:
    out=bytearray(raw)
    for i in range(len(out)):
        out[i]^=key&255
        key=((key<<1)^(0x1021 if key&0x8000 else 0))&0xFFFF
    return bytes(out)

def _sfc(raw:bytes)->bytes:
    out=bytearray(raw)
    for i in range(0,len(out),32):
        out[i:i+32]=_crypt(out[i:i+32],0x980F^(i>>2))
    return bytes(out)

def _identity_marker(identity:str)->bytes:
    return bytes(((ord(identity[i])+i+1)&255) if i<len(identity) else 0x7D for i in range(20))

def fwsc_final_app(raw:bytes,identity:str)->bytes:
    """Authenticate FWSC, decrypt flash and verify manufacturer JLFS/app CRCs."""
    require(len(raw)==699956,'unexpected pinned firmware package length')
    body=bytearray();markers=[]
    for i in range(20):
        off=i*48;body+=raw[off:off+47];markers.append(raw[off+47])
    body+=raw[960:]
    require(bytes(markers)==_identity_marker(identity),'FWSC identity framing mismatch')
    logical=bytes(body)
    head=_crypt(logical[:64]);head_crc,table_crc,_,n,_,_,chip=struct.unpack('<HHIHHI48s',head)
    require(chip.split(b'\0',1)[0]==b'AC791N' and n==8,'FWSC table/chip mismatch')
    require(_crc(head[2:])==head_crc and _crc(logical[64:64+n*80])==table_crc,
            'FWSC header or table checksum invalid')
    entries={};intervals=[]
    for i in range(n):
        row=_crypt(logical[64+i*80:64+(i+1)*80])
        typ,idx,c,res,off,nbytes,n2,other,name=struct.unpack('<HHHHIII44s16s',row)
        key=name.split(b'\0',1)[0].decode('ascii','strict')
        require(key not in entries and off>=64+80*n and off+nbytes<=len(logical),
                'FWSC member out of bounds or duplicated')
        require(all(off+nbytes<=lo or hi<=off for lo,hi in intervals),'overlapping FWSC entry')
        intervals.append((off,off+nbytes));blob=logical[off:off+nbytes]
        if key in ('flash.bin','info.log','ota.bin','tail.bin'):
            require(_crc(blob)==c,'FWSC member CRC mismatch: '+key)
        entries[key]=blob
    require(len(entries)==8 and 'flash.bin' in entries,'expected eight FWSC members')
    flash=entries['flash.bin']
    require(len(flash)==FLASH_END,'unexpected encrypted flash span')
    region=_sfc(flash[FLASH_START:FLASH_END]);jlfs=[]
    for i in range(7):
        row=region[i*32:(i+1)*32]
        require(_crc(row[2:])==struct.unpack_from('<H',row,0)[0],'JLFS header checksum mismatch')
        dcrc,addr,length,flags,resv,idx,name=struct.unpack_from('<HIIBBH16s',row,2)
        jlfs.append((name.split(b'\0',1)[0].decode('ascii'),addr,length,dcrc))
    require([x[0] for x in jlfs]==['app_area_head','app.bin','cfg_tool.bin','VM','PRCT','BTIF','USR'],
            'manufacturer JLFS directories changed')
    require(jlfs[1][1:3]==(APP_START,APP_SLOT) and jlfs[3][1:3]==(0x93000,0x56000),
            'manufacturer flash geometry changed')
    require(_crc(region[APP_START:APP_START+APP_SLOT])==jlfs[1][3],'final app CRC mismatch')
    require(_crc(region[32:jlfs[0][2]])==jlfs[0][3],'app-area CRC mismatch')
    app=bytes(region[APP_START:APP_START+APP_SLOT])
    require(app[:4]==bytes.fromhex('04818000'),'unexpected final app entrypoint')
    require(app.count(identity.encode())==2,'unexpected final firmware identity')
    return app

def load_review_bundle(path: Path) -> dict:
    path=Path(path).expanduser()
    require(path.is_file() and not path.is_symlink(),'review bundle missing or symlink')
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None,'damaged review ZIP')
        names=z.namelist()
        require(len(names)==len(set(names)),'duplicate archive entries')
        matches=[(version,fw,sha) for version,(fw,sha) in BUNDLES.items() if fw in names]
        require(len(matches)==1,'not a known FM-1_791/792 review bundle')
        version,fw,sha=matches[0]
        require('bboy_beta43.elf' in names and 'bboy_beta43.bin' in names,'linked ELF / BIN missing')
        firmware=z.read(fw)
        require(digest(firmware)==sha,'firmware hash differs from independent review')
        elf=z.read('bboy_beta43.elf'); linked_bin=z.read('bboy_beta43.bin')
    source_samples=elf_rom_samples(elf)
    source_bank=b''.join(source_samples[c] for c in 'ABC')
    require(digest(source_bank)=='a01e7e673fd7f43d3c123cfdb63256121d6e28f1f5315bae001db7828cc1a3a3',
            'unrecognised pre-rebank compiler source assets')
    require(linked_bin.count(source_bank)==1,'prebank source not unique in compiled BIN')
    off=linked_bin.find(source_bank)
    app=fwsc_final_app(firmware,version)
    combined=app[off:off+3*FRAMES]
    require(len(combined)==3*FRAMES and digest(combined)==BANK_SHA,
            'final packaged sample bank SHA mismatch')
    samples={ch:combined[i*FRAMES:(i+1)*FRAMES] for i,ch in enumerate('ABC')}
    require(app.count(combined)==1,'final ROM audio not unique')
    require(linked_bin[off:off+3*FRAMES]!=combined,
            'expected custom A/B/C bank carry missing from packaged firmware')
    
    # These positions are independently derived, not taken from a supplied report.
    positions={ch: FLASH_APP_START+off+i*FRAMES for i,ch in enumerate('ABC')}
    require(positions['C']+FRAMES<=0x93000,'samples outside manufacturer app partition')
    return dict(version=version,firmware_sha=sha,elf_sha=digest(elf),app_sha=digest(app),
                bank_sha=BANK_SHA,positions=positions,samples=samples,
                app_bank_offset=off)

def geometry(record:dict) -> dict:
    positions=record['positions']
    result={}
    for ch in 'ABC':
        begin=positions[ch];end=begin+FRAMES
        first=(begin//FLASH_ERASE_SECTOR)*FLASH_ERASE_SECTOR
        finish=((end+FLASH_ERASE_SECTOR-1)//FLASH_ERASE_SECTOR)*FLASH_ERASE_SECTOR
        preceding=begin-first;following=finish-end
        overlap=[]
        for other in 'ABC':
            if other==ch:continue
            o=positions[other]
            if max(first,o)<min(finish,o+FRAMES):overlap.append(other)
        result[ch]={"start":f'0x{begin:05X}',"end_exclusive":f'0x{end:05X}',
                    "first_erase_sector":f'0x{first:05X}',"erase_end_exclusive":f'0x{finish:05X}',
                    "bytes_before_audio_in_erase_window":preceding,
                    "bytes_after_audio_in_erase_window":following,
                    "neighbouring_audio_damaged_by_direct_erase":overlap,
                    "safe_to_erase_in_place":not (preceding or following or overlap)}
    return {"firmware":record['version'],"pinned_firmware_sha256":record['firmware_sha'],
            "bank_sha256":record['bank_sha'],"sample_count":3,"slot_bytes":FRAMES,
            "sector_bytes":FLASH_ERASE_SECTOR,"layout":result,
            "direct_in_place_hot_swap_safe":all(v['safe_to_erase_in_place'] for v in result.values()),
            "sample_flash_write_enabled":False,
            "note":"ROM samples are mixed into the firmware app; a future aligned, protected asset layout is required."}

def formatted_geometry(record:dict) -> str:
    g=geometry(record)
    text=[f"STAGE AG — {record['version']} AUDITED ROM AUDIO GEOMETRY",
          'FWSC SHA256: '+record['firmware_sha'],
          'Combined A/B/C SHA256: '+record['bank_sha'],
          'ELF-derived, compiled-BIN-cross-checked; physical flash app data begins at 0x04120.',
          '4KiB erase sectors, 76,800 bytes per sample (14,400Hz G.711 mu-law).','']
    for ch,x in g['layout'].items():
        text.extend([f"Sample {ch} [{x['start']}, {x['end_exclusive']})",
              f"  Erase would affect [{x['first_erase_sector']}, {x['erase_end_exclusive']})",
              f"  Outside sample: {x['bytes_before_audio_in_erase_window']} B before / {x['bytes_after_audio_in_erase_window']} B after",
              f"  Other sample(s) hit: {', '.join(x['neighbouring_audio_damaged_by_direct_erase']) or 'none'}",''])
    text+=['VERDICT: DO NOT ERASE ANY OF THESE EMBEDDED AUDIO WINDOWS IN PLACE.',
           'A single active copy per asset is the goal, but only in a new, aligned, verified writable region.',
           'The experimental project sectors 0xA0000..0xA3FFF and OEM VM are NOT available by default.',
           'Stage AG does not change firmware, storage permissions, sample playback or device state.']
    return '\n'.join(text)+'\n'

def _source_project(path:Path | None):
    if path is None:return None
    path=Path(path).expanduser()
    require(path.is_file() and not path.is_symlink(),'Companion project export absent or symlink')
    require(0<path.stat().st_size<=256*1024,'Companion project export empty or unexpectedly large')
    return path.read_bytes()

def create_vault(record:dict, destination:Path, project:Path | None=None) -> dict:
    """Create a locally recoverable archive, not a verified current-device dump."""
    data=_source_project(project)
    manifest={'format':MAGIC,'version':1,'device_asset_source':record['version'],
        'fwsc_sha256':record['firmware_sha'],'linked_app_sha256':record['app_sha'],
        'sample_bank_sha256':record['bank_sha'],
        'sampling':{'rate_hz':RATE,'codec':'G.711 mu-law, mono','bytes_per_slot':FRAMES},
        'samples':{ch:{'file':f'samples/{ch}.ulaw','bytes':FRAMES,
                  'sha256':digest(record['samples'][ch])} for ch in 'ABC'},
        'project':({'file':'project/companion_export.bin','bytes':len(data),'sha256':digest(data),
                    'original_filename':Path(project).name} if data is not None else None),
        'project_export_attached':data is not None,
        'current_device_project_readback_verified':False,
        'complete_current_device_project_proven':False,
        'restore_available':'LOCAL_FILES_ONLY',
        'warning':('ROM audio extracted from SHA-pinned review firmware, NOT a live device sample readback. '
                   'A project export, if attached, is user-supplied and NOT independently matched to the device. '
                   'Current Companion/FW does not import this archive as a complete project.')}
    dest=Path(destination).expanduser()
    require(dest.suffix=='.bbcrate','output must use .bbcrate extension')
    require(not dest.exists(),'archive already exists (never overwrite an earlier backup)')
    require(dest.parent.is_dir(),'output parent folder missing')
    fd,tmp=tempfile.mkstemp(prefix='.stageag-',suffix='.tmp',dir=dest.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for ch in 'ABC':z.writestr(f'samples/{ch}.ulaw',record['samples'][ch])
            if data is not None:z.writestr('project/companion_export.bin',data)
            z.writestr('manifest.json',(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode())
        verify_vault(Path(tmp))
        require(not dest.exists(),'output appeared while saving; refusing overwrite')
        os.rename(tmp,dest)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return manifest

def verify_vault(path:Path) -> dict:
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None,'archive ZIP checksum bad')
        names=z.namelist()
        require(len(names)==len(set(names)),'duplicate archive file names')
        require('manifest.json' in names,'manifest missing')
        m=json.loads(z.read('manifest.json'))
        require(m.get('format')==MAGIC and m.get('version')==1,'unexpected backup format')
        require(m.get('sample_bank_sha256')==BANK_SHA,'sample bank not pinned')
        require(m.get('fwsc_sha256') in [x[1] for x in BUNDLES.values()],'unverified firmware provenance')
        expected={'manifest.json'}
        samples=[]
        for ch in 'ABC':
            item=m['samples'][ch];name=f'samples/{ch}.ulaw'
            require(item.get('file')==name and item.get('bytes')==FRAMES,'bad sample metadata')
            require(name in names,'missing sample '+ch)
            buf=z.read(name)
            require(len(buf)==FRAMES and digest(buf)==item['sha256'],'corrupted sample '+ch)
            samples.append(buf);expected.add(name)
        require(digest(b''.join(samples))==BANK_SHA,'combined sample payload differs')
        pr=m.get('project')
        require(bool(pr)==bool(m.get('project_export_attached')),'project presence mismatch')
        if pr:
            name='project/companion_export.bin'
            require(pr.get('file')==name and name in names,'project missing')
            buf=z.read(name)
            require(0<len(buf)<=256*1024 and len(buf)==pr['bytes'] and digest(buf)==pr['sha256'],
                    'project contents corrupt')
            expected.add(name)
        require(set(names)==expected,'unexpected archive member')
        require(m.get('complete_current_device_project_proven') is False,
                'do not mislabel local archive as verified live project')
        return m

def restore_local(vault:Path, directory:Path) -> dict:
    """Restore to an EMPTY folder, never claim the FM-1 supports importing this archive."""
    folder=Path(directory).expanduser()
    require(not folder.exists(),'restore target already exists')
    m=verify_vault(Path(vault).expanduser())
    require(folder.parent.is_dir(),'restore parent folder absent')
    with zipfile.ZipFile(Path(vault).expanduser()) as z:
        folder.mkdir()
        try:
            for ch in 'ABC':
                (folder/f'{ch}.ulaw').write_bytes(z.read(f'samples/{ch}.ulaw'))
            if m['project']:
                (folder/'companion_project_export.bin').write_bytes(z.read('project/companion_export.bin'))
            (folder/'manifest.json').write_text(json.dumps(m,sort_keys=True,indent=2)+'\n')
        except BaseException:
            import shutil
            shutil.rmtree(folder)
            raise
    return m

def future_swap_policy(asset_type:str, device_project_verified_blank:bool,
                       current_project_backup_verified:bool, writable_region_verified:bool) -> tuple[bool,str]:
    """Specification gate; NO existing firmware satisfies writable_region_verified."""
    if asset_type not in ('phrase','drum'):
        return False,'Unknown asset'
    if not writable_region_verified:
        return False,'No independently approved audio-write partition on current firmware'
    if asset_type=='drum':return True,'Drum note/step mappings are retained; sound replacement allowed'
    if not device_project_verified_blank:
        return False,'Phrase replacement requires a device-verified blank project'
    if not current_project_backup_verified:
        return False,'Phrase replacement requires an independently verified Companion project+audio backup'
    return True,'Phrase replacement authorised by future firmware policy only'
