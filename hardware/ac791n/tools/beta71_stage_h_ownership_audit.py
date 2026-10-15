#!/usr/bin/env python3
"""Stage H: evidence-bounded offline flash ownership / updater audit.

NO USB/MIDI, NO firmware build, NO flash writer, NO persistent device writes.
Inputs are already provided by user and their existing hardware repo.
"""
from __future__ import annotations
import binascii, hashlib, json, re, struct, sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[2]
BUILD = ROOT/'hardware/ac791n/build'
BACKUP = Path.home()/'Documents/FM1 B-Boy/StageG_Gap_Backup_750.bin'
FW = BUILD/'FM1_BBoy_Beta71_StageG_FM-1_750_REVIEW_ONLY.fwsc'
SRC = BUILD/'beta43_src/bboy_beta43.c'
STOCK = ROOT/'hardware/ac791n/reference/FM-1.fwsc'
EXPECTED = {
    'gap': '0fbba07a833d4dcfc7024eaf313661a0ba8f80a05c6d29b8801c612e10e60dee',
    'stageg': '01be9ed42b64101f396d2661817a11af0d4f9ca732890e4e23c1754f91800149',
    'src': '1cc81bbcabdbdfc8e146324ab295ba55e1b12f6e3f9df9eef5ee1976a294b840',
    'stock': 'db1642b2b6fa5c2cccb11ffd13878068bb28601678d3644049f99dc40e7edb8a',
    'ota': 'ef1f2db89b011fa53e71df363f0122de0ea896618c53fb53e8da676322004541',
}
FLASH_GATE = '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)'

def sha(data): return hashlib.sha256(data).hexdigest()
def must(condition, message):
    if not condition: raise ValueError('STOP: '+message)

def enc(data, off, n):
    key=0xffff
    for i in range(n):
        data[off+i] ^= key & 0xff
        key=((key<<1) ^ (0x1021 if key & 0x8000 else 0)) & 0xffff

def parse_fwsc(buf):
    """Bounded official UFW parser; detects truncation and payload corruption."""
    must(len(buf)>=960, 'truncated UFW')
    head=bytearray(b''.join(buf[i*48:i*48+47] for i in range(20)))
    must(len(head)==940, 'unexpected striped UFW header')
    enc(head,0,64)
    hcrc,lcrc,_,nent,_,_,chip=struct.unpack_from('<HHIHHI48s',head)
    must(binascii.crc_hqx(head[2:64],0)==hcrc,'UFW header CRC mismatch')
    must(1 <= nent <= 10, 'invalid number of UFW entries')
    limit=64+nent*80
    must(limit<=len(head),'UFW entry table too long')
    must(binascii.crc_hqx(head[64:limit],0)==lcrc, 'UFW table CRC mismatch')
    skew=20
    files={}
    for off in range(64,limit,80):
        enc(head,off,80)
        typ,_,crc16,_,pos,n,_,_,name=struct.unpack_from('<HHHHIII44s16s',head,off)
        label=name.partition(b'\0')[0].decode('ascii')
        must(label not in files,'duplicate outer entry '+label)
        must(pos >= 0 and n >= 0 and pos+skew+n <= len(buf), 'bad UFW payload bounds')
        raw=buf[pos+skew:pos+skew+n]
        if typ in (0,100,255):
            must(binascii.crc_hqx(raw,0)==crc16,'outer CRC mismatch: '+label)
        files[label]=raw
    must(chip.partition(b'\0')[0]==b'AC791N','chip mismatch')
    return files

def verify_inputs(backup=BACKUP, fw=FW, src=SRC, stock=STOCK):
    must(backup.is_file(), 'missing actual Stage G backup '+str(backup))
    raw=backup.read_bytes()
    must(len(raw)==16384, 'gap byte count must be 16 KiB')
    must(sha(raw)==EXPECTED['gap'], 'gap backup SHA mismatch')
    must(raw==b'\xff'*16384, 'gap is no longer the pinned erased readback')
    manifest=backup.with_name(backup.name+'.json')
    must(manifest.is_file(),'Stage G JSON manifest missing')
    info=json.loads(manifest.read_text())
    must(info.get('firmware_confirmed')=='FM-1_750' and info.get('physical_begin')=='0x93000'
         and info.get('physical_end_exclusive')=='0x97000' and info.get('bytes')==16384,
         'Stage G manifest coordinates/identity invalid')
    must(info.get('sha256')==EXPECTED['gap'] and info.get('all_ff') is True
         and info.get('storage_write_authorised_bytes')==0, 'Stage G manifest content invalid')
    must(fw.is_file() and sha(fw.read_bytes())==EXPECTED['stageg'],'Stage G FWSC missing or SHA mismatch')
    candidate_files=parse_fwsc(fw.read_bytes())
    must(len(candidate_files['flash.bin'])==0x93000,'app image footprint shifted')
    must(sha(candidate_files['ota.bin'])==EXPECTED['ota'],'protected official OTA loader changed')
    must(src.is_file() and sha(src.read_bytes())==EXPECTED['src'],'generated Stage G source mismatch')
    s=src.read_text()
    must(s.count(FLASH_GATE)==1,'original OTA-only flash gate altered')
    must('bb71g_gap_service()' in s and 'bb71_snapshot_allowed' in s,'Stage G or RAM-save hooks missing')
    state={'gap_sha':sha(raw),'stageg_sha':sha(fw.read_bytes()),'ota_sha':sha(candidate_files['ota.bin']),
           'ota_size':len(candidate_files['ota.bin']),'source_sha':sha(src.read_bytes()),
           'flash_bin_size':len(candidate_files['flash.bin']),'stock_present':stock.is_file(),
           'stock_ota_same':None,'stock_sha':None}
    if stock.is_file():
        sraw=stock.read_bytes()
        must(sha(sraw)==EXPECTED['stock'],'stock firmware SHA mismatch')
        sf=parse_fwsc(sraw)
        state['stock_ota_same']=sf['ota.bin']==candidate_files['ota.bin']
        must(state['stock_ota_same'],'Stage G OTA does not match pinned stock reference')
        state['stock_sha']=sha(sraw)
    return state

def render(state, model_checks):
    lines=[
    'FM-1 B-BOY BETA 7.1 — STAGE H NONVOLATILE SAVE OWNERSHIP / UPDATE AUDIT',
    '='*79,
    'MODE: OFFLINE ONLY; firmware unchanged; zero device flash writes or erases.',
    'PINNED INSTALLED STAGE G: FM-1_750',
    'Stage G FWSC SHA-256: '+state['stageg_sha'],
    'Stage G generated C SHA-256: '+state['source_sha'],
    'Stage G physical backup SHA-256: '+state['gap_sha'],
    'Stage G four sectors: 16384/16384 bytes 0xFF; measured earlier on device.',
    '',
    'MANUFACTURER AND FWSC LAYOUT (EXACT FILE EVIDENCE)',
    'FWSC flash.bin physical footprint: 0x00000..0x93000 (end exclusive).',
    'Manufacturer JLFS VM descriptor (Stage E/F): 0x97000..0xED000.',
    'Proposed private area: 0x93000..0x97000; 4 sectors of 4096 bytes.',
    'Stock OTA loader outer payload SHA-256: '+state['ota_sha'],
    'Stock OTA loader outer payload bytes: '+str(state['ota_size']),
    'Stock image: '+('PASS, verified pinned V15' if state['stock_present'] else 'NOT FOUND: original FWSC not rechecked here'),
    'Outer OTA same as pinned stock: '+('YES (byte-identical)' if state['stock_ota_same'] else 'NOT RECHECKED (pinned OTA SHA matches)'),
    'IMPORTANT: OTA payload equality is NOT proof of preservation of outside-image sectors.',
    'Original source FL_RANGE_OK still restricts app write to 0xE0000..0xE5000.',
    'No authorised B-Boy project write range is currently present.',
    '',
    'UPDATE MACHINERY — EVIDENCE VS LIMITS',
    'The official OTA payload is packaged unchanged, but its proprietary runtime',
    'erase/defrag/update-record behaviour in 0x93000..0x97000 is not established.',
    'The open-source third-party SLOOP loader provides a useful warning:',
    'it scans update records at 4KiB-sector-end -256 offsets spanning this',
    'candidate range, and can erase a sector if a valid record is detected.',
    'SLOOP LOADER IS NOT PROOF THAT THE OFFICIAL LOADER DOES THIS.',
    'Ref: https://github.com/isod89/sloop-fm1/blob/main/firmware/loader/ldr_core.c',
    'Third-party loader scan page overlap with proposed journal metadata:',
    '  Copy A metadata: 0x94F00..0x94FFF (within sector-end page)',
    '  Copy B metadata: 0x96F00..0x96FFF (within sector-end page)',
    '  Third-party record scan includes both addresses; conflict must be assessed.',
    'M-UPGRADE accepted and installed alternate three-digit FM-1_750: proven by user.',
    '',
    'JOURNAL GEOMETRY & NOR-PROGRAM MODEL',
    'A: 0x93000..0x95000; B: 0x95000..0x97000.',
    'Each has two 4096-byte erase sectors; 256-byte program-page boundary.',
    'Per-slot project maximum 7936 bytes; final 256 bytes reserved as metadata.',
    'Commit is the final 4 bytes of the last metadata page, programmed LAST.',
    f'PASS: {model_checks} host-only NOR/page/erase/torn-commit simulation assertions.',
    'This model tests 1->0 page-program rules; it does NOT test physical chip timing,',
    'flash driver RAM-execution, XIP disable/restore, watchdog or real power cuts.',
    'Current Stage D record capacity: 8192 bytes. Difference vs slot: 256 bytes.',
    'CAPACITY GATE: BLOCKED unless bounded live encoder proves every save <=7936',
    'or a newly validated compact form is implemented; never silently truncate.',
    '',
    'OWNERSHIP, UPGRADE AND RECOVERY DECISION',
    'Read-only contents proof: PASS.',
    'Stock loader erase map over gap: NOT PROVEN.',
    'Legitimate private namespace: NOT PROVEN.',
    'Programmed-data retention across full M-UPGRADE/stock restore: NOT PROVEN.',
    'Full VM/USR/settings backup and tested restoration: NOT PROVEN.',
    'Stage D -> persistent journal exact worst-case-size compatibility: NOT PROVEN.',
    'PERSISTENT WRITABLE FLASH CAPACITY AUTHORISED: ZERO BYTES.',
    'NO DEVICE WRITES OR ERASES; NO NEW FIRMWARE GENERATED OR INSTALLED.',
    '',
    'NEXT SAFE CHOICES',
    '(1) Source/vendor documentation or audited replacement namespace + backed-up VM.',
    '(2) Inspect the official update loader code/disassembly for physical erase ranges.',
    '(3) Implement exact bounded writer in a HOST mock and compact Stage D encoder.',
    '(4) Only after explicit new authorisation, separately audited real-device plan.',
    ]
    return '\n'.join(lines)+'\n'

def main():
    from beta71_stage_h_nor_model import run_exhaustive_model
    try:
        state=verify_inputs(); count=run_exhaustive_model()
    except (ValueError, OSError, KeyError, AssertionError) as e:
        print('STAGE H STOP:',e,file=sys.stderr);return 1
    BUILD.mkdir(parents=True,exist_ok=True)
    out=BUILD/'Beta71_StageH_Storage_Ownership_Update_Audit.txt'
    out.write_text(render(state,count))
    print(out.read_text())
    print('REPORT:',out)
    return 0
if __name__=='__main__':raise SystemExit(main())
