"""FM-1 B-Boy Companion v0.14.25: audited *offline* fixed-ROM bank installer handoff.

No USB I/O or physical flash writes. Generates FWSC candidates only from a
pinned hardware-confirmed FM-1_996 build and independently verifies output.
"""
from __future__ import annotations
import hashlib, json, os, re, shutil, struct, tempfile, zlib
from pathlib import Path
import bboy_rom_format14 as fmt
import bboy_fw_audit14 as audit

PINNED_BASE_SHA = 'c6bbeb284013c84bfb64686cd41b56525b25f5f6ac67532129c0ccd2a4fb2940'
BASE_ID = 'FM-1_773'
BASE_FILE = Path(__file__).resolve().parent/'firmware'/'FM1_BBoy_Confirmed_FM-1_773.fwsc'
FORMAT = 'BBOY_PREP_BANK_V1'
SLOT = 76800
NEXT_MIN=774
NEXT_MAX=774   # only FM-1_773 -> 774 compressor sample-refresh sequence independently audited

def sha(b: bytes)->str: return hashlib.sha256(b).hexdigest()
def stop(condition,msg):
    if not condition: raise ValueError('STOP: '+msg)

def get_bank(folder):
    folder=Path(folder).expanduser()
    b=folder/'ABC_3track_14400_ulaw.bank'
    m=folder/'bank_manifest.json'
    stop(b.is_file() and m.is_file(), 'Prepare A/B/C and Build A/B/C bank first (fixed ROM format; not .bbpool).')
    raw=b.read_bytes()
    meta=json.loads(m.read_text(encoding='utf-8'))
    stop(len(raw)==3*SLOT and meta.get('format')==FORMAT and meta.get('track_order')=='ABC', 'incorrect fixed A/B/C bank')
    stop(meta.get('flashable') is False and meta.get('rate_hz')==14400 and meta.get('bytes')==len(raw) and meta.get('sha256')==sha(raw), 'bank metadata/hash mismatch')
    stop(set(meta.get('slots',{}))==set('ABC'), 'expected exactly three slots')
    result={}
    for i,key in enumerate('ABC'):
        sample=raw[i*SLOT:(i+1)*SLOT]
        entry=meta['slots'][key]
        stop(entry.get('format')=='BBOY_SAMPLE_V1' and entry.get('slot')==key and entry.get('bytes')==SLOT and entry.get('frame_count')==SLOT and entry.get('sample_rate')==14400, key+' sample format mismatch')
        stop(entry.get('sha256')==sha(sample) and entry.get('crc32')==f'{zlib.crc32(sample)&0xffffffff:08x}', key+' sample checksum mismatch')
        # If per-track files exist, verify; their absence is allowed for a bank+manifest pair.
        for name in [key+'.ulaw', key+'.json']:
            if (folder/name).is_file():
                if name.endswith('.ulaw'): stop((folder/name).read_bytes()==sample, key+' raw sample differs from bank')
                else:stop(json.loads((folder/name).read_text()).get('sha256')==sha(sample), key+' slot json hash mismatch')
        result[key]=sample
    return raw,meta,result

def candidate_id(current_device,output_folder):
    current_device=current_device.strip()
    stop(bool(re.fullmatch(r'FM-1_\d{3}',current_device)), 'Enter firmware identity exactly as displayed: FM-1_773')
    current=int(current_device[-3:])
    stop(current==773, 'Only the audited FM-1_773 compressor is supported as a firmware base')
    output_folder=Path(output_folder).expanduser()
    numbers=[]
    if output_folder.is_dir():
        for f in output_folder.glob('FM1_BBoy_CustomROM_FM-1_*_ABC.fwsc'):
            m=re.fullmatch(r'FM1_BBoy_CustomROM_FM-1_(\d{3})_ABC\.fwsc',f.name)
            if m:numbers.append(int(m.group(1)))
    n=max([current]+numbers)+1
    stop(NEXT_MIN<=n<=NEXT_MAX,'This compiler prepares FM-1_774 from the pinned FM-1_773 compressor only. New feature firmware requires a refreshed compiler; no wraparound.')
    return 'FM-1_'+str(n)

def build_candidate(reference:bytes,samples:dict[str,bytes],new_id:str)->bytes:
    stop(sha(reference)==PINNED_BASE_SHA,'audited FM-1_773 compressor baseline SHA-256 mismatch; refusing to build')
    stop(bool(re.fullmatch(r'FM-1_774',new_id)), 'target identity must be FM-1_774')
    stop(set(samples)==set('ABC') and all(len(samples[k])==SLOT for k in 'ABC'),'all three fixed sample slots required')
    fmt.BASELINE_ID=BASE_ID
    clear=fmt.unwrap(reference)
    files,area,rows,original_app=fmt.parse(clear)
    old_area=bytes(area)
    old_payload=b''.join(original_app[fmt.OFFSETS[k]:fmt.OFFSETS[k]+SLOT] for k in 'ABC')
    stop(sha(old_payload)=='d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4','pinned FM-1_773 sample offsets or original bank invalid')
    stop(sha(old_payload)!=sha(b''.join(samples[k] for k in 'ABC')), 'bank is identical to FM-1_773; no update needed')
    allowed=bytearray(len(area)); allowed[:64]=b'\x01'*64
    for k in 'ABC':
        start=fmt.APP_START+fmt.OFFSETS[k]
        area[start:start+SLOT]=samples[k]
        allowed[start:start+SLOT]=b'\x01'*SLOT
    ident=BASE_ID.encode('ascii')
    sites=[];index=0
    while (index:=original_app.find(ident,index))>=0:
        sites.append(index)
        index+=len(ident)
    stop(sites==[0x81404,0x81eb2],'linked version identity sites moved; stop')
    for site in sites:
        pos=fmt.APP_START+site+7
        area[pos]=ord(new_id[-1]);allowed[pos]=1
    fmt.update_row(area,32,fmt.crc(area[fmt.APP_START:fmt.APP_START+fmt.APP_SLOT]))
    fmt.update_row(area,0,fmt.crc(area[32:fmt.AREA_LENGTH]))
    stop(all(x==y or allowed[i] for i,(x,y) in enumerate(zip(old_area,area))),'unexpected decrypted firmware change')
    entry=files['flash.bin']; flash=bytearray(entry['data'])
    flash[fmt.FLASH_START:fmt.FLASH_END]=fmt.sfc(area)
    clear[entry['offset']:entry['offset']+len(flash)]=flash
    row=bytearray(entry['row']);struct.pack_into('<H',row,4,fmt.crc(flash))
    clear[entry['row_at']:entry['row_at']+80]=fmt.crypt(row)
    hd=bytearray(fmt.crypt(clear[:64]))
    struct.pack_into('<H',hd,2,fmt.crc(clear[64:64+8*80]))
    struct.pack_into('<H',hd,0,fmt.crc(hd[2:]))
    clear[:64]=fmt.crypt(hd)
    # Rewrap with *target* installer identity, not BASE_ID.
    output=bytearray();p=0
    for mark in fmt.marker(new_id):
        output+=clear[p:p+47];output.append(mark);p+=47
    output+=clear[p:]
    stop(len(output)==len(reference),'firmware image size changed')
    return bytes(output)

def prepare_update(folder,output_folder,current_id):
    raw,meta,samples=get_bank(folder)
    out=Path(output_folder).expanduser()
    new_id=candidate_id(current_id,out)
    base=BASE_FILE.read_bytes()
    stop(sha(base)==PINNED_BASE_SHA,'bundled hardware-confirmed firmware failed verification')
    candidate=build_candidate(base,samples,new_id)
    # IMPORTANT: verifier uses its own independently implemented parser.
    checks=audit.verify(base,candidate,raw,meta)
    out.mkdir(parents=True,exist_ok=True)
    dst=out/('FM1_BBoy_CustomROM_'+new_id+'_ABC.fwsc')
    report=out/('FM1_BBoy_'+new_id+'_Verification.txt')
    stop(not dst.exists() and not report.exists(),'output already exists; never overwrite a firmware candidate')
    report_txt='\n'.join([
      'B-BOY COMPANION v0.14.25 — FM-1_773 COMPRESSOR SAMPLE-ONLY UPDATE',
      'NO USB FLASH/WRITE PERFORMED. Install with M-UPGRADE only after user confirmation.',
      'PINNED AUDITED COMPRESSOR SOURCE: '+BASE_ID, 'SOURCE SHA256: '+PINNED_BASE_SHA,
      'TARGET IDENTITY: '+new_id,'FWSC SHA256: '+sha(candidate),
      'BANK SHA256: '+sha(raw),'OUTPUT: '+str(dst),
      'SAMPLE FORMAT: fixed 3 x 76800-byte G.711 u-law mono @ 14400 Hz',
      'NOTE: manufacturer VM persistence is NOT authorised.',
      'NOTE: new version FM-1_774 only; developer must re-audit before a subsequent firmware generation.',
      'NOTE: offline structural audit is not proof of hardware success.',
      'VERIFICATION: '+str(len(checks))+' checks PASS','',*['PASS: '+check for check in checks],''])
    # Perform every check first and stage in same folder, then link files without overwriting.
    with tempfile.TemporaryDirectory(prefix='.bboy_v13_',dir=out) as tmp:
        t=Path(tmp);temp_fw=t/dst.name;temp_r=t/report.name
        temp_fw.write_bytes(candidate);temp_r.write_text(report_txt,encoding='utf-8')
        stop(sha(temp_fw.read_bytes())==sha(candidate),'staged FWSC hash changed')
        stop(not dst.exists() and not report.exists(),'output collision')
        os.link(temp_fw,dst)   # Exclusive create: never overwrite existing firmware
        try:os.link(temp_r,report)
        except Exception:
            dst.unlink(missing_ok=True);raise
    return {'identity':new_id,'fwsc':dst,'report':report,'sha256':sha(candidate),'bank_sha256':sha(raw),'checks':len(checks)}
