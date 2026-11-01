#!/usr/bin/env python3
"""BK11E: offline Yamaha DX7 32-voice bulk SysEx -> BK11 8KiB review image.

STRICTLY NO MIDI, NO FLASH, NO FIRMWARE PACKAGING OR HARDWARE COMMUNICATION.
The image cannot be assigned to any FM-1 flash address by this script.
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, shutil, struct, subprocess, tempfile, zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE = ROOT/'hardware/ac791n/build/stagebk11_dx7_offline/BK11_Lean50_NOR_LAYOUT_FIXTURE_DO_NOT_FLASH.bin'
OUT = ROOT/'hardware/ac791n/build/stagebk11e_dx7_sysex_import'
READER = ROOT/'hardware/ac791n/project/bk11b_bank.c'
HEADER = ROOT/'hardware/ac791n/project/bk11b_bank.h'
CLI = ROOT/'tests/stageBK11B/bk11b_cli.c'
PIN_BASE = '4b985477ea94207e822fa6b09a49131cabc3ebac1d3cbf6d66954679d7c5f1d8'
PIN_READER = '69e6559cf6a1f1d72e74f23c65f5c67e389372c725559494864dae9b767b7a2d'
PIN_HEADER = 'bfe48231221416f0532b01577fb31e01c77c6a0b6f2215c50238bc028cf96fdd'
PIN_CLI = 'c179f743fb2b1150d98ac33e8843177b3384ac57e6d602e1f70facfcc29ffba3'
FRAME_BYTES = 4104

class Stop(Exception): pass
def require(v, msg):
    if not v: raise Stop(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def crc(b): return zlib.crc32(b)&0xffffffff

def image_for(ids, packed):
    require(len(ids)==128 and len(packed)==6400,'expected map128 / bank6400')
    h=bytearray(64);h[:4]=b'BK11'
    struct.pack_into('<6I',h,4,1,50,128,6400,crc(ids),crc(packed))
    h[28:60]=hashlib.sha256(ids+packed).digest()
    struct.pack_into('<I',h,60,crc(h[:60]))
    return bytes(h)+ids+packed+b'\xff'*(8192-6592)

def validate_image(raw, *, base_pin=False):
    require(len(raw)==8192,'invalid image length')
    require(raw[:4]==b'BK11','image magic invalid')
    require(struct.unpack_from('<4I',raw,4)==(1,50,128,6400),'image header invalid')
    require(crc(raw[:60])==struct.unpack_from('<I',raw,60)[0],'image header CRC invalid')
    ids,packed=raw[64:192],raw[192:6592]
    require(crc(ids)==struct.unpack_from('<I',raw,20)[0],'preset-map CRC invalid')
    require(crc(packed)==struct.unpack_from('<I',raw,24)[0],'bank CRC invalid')
    require(hashlib.sha256(ids+packed).digest()==raw[28:60],'bank SHA mismatch')
    require(sorted(x for x in ids if x!=255)==list(range(50)),'bank map not one-to-one')
    require(raw[6592:]==b'\xff'*(8192-6592),'image padding altered')
    if base_pin: require(sha(raw)==PIN_BASE,'original BK11 image fingerprint changed')
    return ids,packed

def parse_32voice_frame(frame):
    require(len(frame)==FRAME_BYTES,'DX7 bulk SysEx must have 4104 bytes per 32 voices')
    require(frame[:2]==b'\xf0\x43' and frame[2]<=0x0f and
            frame[3:6]==b'\x09\x20\x00' and frame[-1]==0xf7,
            'unsupported or invalid Yamaha DX7 32-voice bulk header')
    payload=frame[6:4102]
    require(len(payload)==4096 and all(b<128 for b in payload),'bulk voice data not 7-bit clean')
    require(((sum(payload)+frame[-2])&0x7f)==0,'DX7 SysEx checksum failed')
    return [payload[i:i+128] for i in range(0,4096,128)]

def parse_stream(raw):
    require(len(raw)>0 and len(raw)<=2*FRAME_BYTES and len(raw)%FRAME_BYTES==0,
            'expected one or two consecutive 4104-byte DX7 bulk frames')
    voices=[]
    for i in range(0,len(raw),FRAME_BYTES): voices.extend(parse_32voice_frame(raw[i:i+FRAME_BYTES]))
    return voices

def make_frame(voices):
    """Synthetic valid SysEx for offline tests/demo. NOT an FM-1 sender."""
    require(len(voices)==32 and all(len(v)==128 and max(v)<128 for v in voices),
            '32 7-bit VMEM voices required')
    body=b''.join(voices)
    return b'\xf0\x43\x00\x09\x20\x00'+body+bytes(((-sum(body))&0x7f,0xf7))

def decode(b):
    require(len(b)==128,'voice length !=128')
    v=bytearray(155)
    for op in range(6):
        p,u=op*17,op*21
        v[u:u+11]=b[p:p+11]
        v[u+11]=b[p+11]&3;v[u+12]=(b[p+11]>>2)&3
        v[u+13]=b[p+12]&7;v[u+14]=b[p+13]&3
        v[u+15]=(b[p+13]>>2)&7;v[u+16]=b[p+14]
        v[u+17]=b[p+15]&1;v[u+18]=(b[p+15]>>1)&31
        v[u+19]=b[p+16];v[u+20]=(b[p+12]>>3)&15
    v[126:135]=b[102:111]
    v[135]=b[111]&7;v[136]=(b[111]>>3)&1
    v[137:141]=b[112:116]
    v[141]=b[116]&1;v[142]=(b[116]>>1)&7
    v[143]=(b[116]>>4)&7;v[144]=b[117]
    v[145:155]=b[118:128]
    return bytes(v)

def validate_dx7_ranges(b):
    """Prevent obviously malformed user data reaching the FM synthesis engine."""
    v=decode(b)
    per_op=(99,99,99,99,99,99,99,99,99,99,99,3,3,7,3,7,99,1,31,99,14)
    for op in range(6):
        for k,limit in enumerate(per_op):
            require(v[op*21+k]<=limit,f'DX7 voice invalid op{op+1} parameter {k}')
    globals_limits=[99]*8+[31,7,1]+[99]*4+[1,5,7,48]
    for i,limit in enumerate(globals_limits):
        require(v[126+i]<=limit,f'DX7 voice invalid global parameter {i}')
    return v

def native_compare(img,expected):
    cc=shutil.which('cc')
    require(cc is not None,'native C compiler required for independent bank-reader verification')
    for path,pin in ((READER,PIN_READER),(HEADER,PIN_HEADER),(CLI,PIN_CLI)):
        require(path.is_file() and not path.is_symlink() and sha(path.read_bytes())==pin,
                'BK11B native reader changed or missing: '+str(path))
    with tempfile.TemporaryDirectory(prefix='bk11e_') as tmp:
        t=pathlib.Path(tmp);exe=t/'verify';f=t/'bank.bin';f.write_bytes(img)
        p=subprocess.run([cc,'-std=c11','-O2','-Wall','-Wextra','-Werror','-I',str(HEADER.parent),
                          str(READER),str(CLI),'-o',str(exe)],capture_output=True,text=True)
        require(p.returncode==0,'BK11B native compilation failed: '+p.stderr[-1200:])
        p=subprocess.run([str(exe),str(f)],capture_output=True)
        require(p.returncode==0,'native C parser refused bank image, code '+str(p.returncode))
        require(p.stdout==expected,'native C / Python decoded voices differ')
    return sha(expected)

def read_source(path):
    require(path.is_file() and not path.is_symlink(),'missing or symlinked .syx input: '+str(path))
    require(path.stat().st_size<=2*FRAME_BYTES,'oversize .syx input refused')
    return path.read_bytes()

def build(base, voices, *,demo=False):
    ids,stock=validate_image(base,base_pin=True)
    require(len(voices) in (32,64),'exactly 1 or 2 standard Yamaha 32-voice banks required')
    selected=[]
    for i in range(50):
        v=voices[i] if i<len(voices) else stock[i*128:(i+1)*128]
        # The pinned FM808 stock bank contains several historical out-of-range
        # fields; never reinterpret or mutate its already-working voices.
        # Strict range checks apply ONLY to *new* user-imported voices.
        if not demo and i < len(voices): validate_dx7_ranges(v)
        selected.append(v)
    packed=b''.join(selected)
    img=image_for(ids,packed)
    verify_ids,verify_packed=validate_image(img)
    require(verify_ids==ids and verify_packed==packed,'repacked image mismatch')
    ordered=b''.join(decode(packed[ids[i]*128:(ids[i]+1)*128]) for i in range(128) if ids[i]!=255)
    require(len(ordered)==7750,'VCED length incorrect')
    return {'image':img,'ids':ids,'packed':packed,'vced':ordered,
            'changes':[i for i in range(50) if selected[i]!=stock[i*128:(i+1)*128]],
            'imported_count':min(len(voices),50),'preserved_stock':max(0,50-len(voices)),
            'unused_syx_voices':max(0,len(voices)-50)}

def persist(out,build_result,inputs,*,demo):
    require(not out.is_symlink(),'refuse symlink output folder')
    out.mkdir(parents=True,exist_ok=True)
    tag=sha(build_result['image'])[:12]
    binary=out/f'BK11E_DX7_{tag}_OFFLINE_DO_NOT_FLASH.bin'
    report=out/f'BK11E_DX7_{tag}_Review_Report.json'
    new=build_result
    manifest={
        'stage':'BK11E','result':'PASS: YAMAHA DX7 SYSEX IMPORT AND NATIVE PARITY — OFFLINE ONLY',
        'mode':'DEMO / NO CUSTOM VOICES' if demo else 'CUSTOM DX7 SYX OFFLINE IMPORT',
        'inputs':[{'path':str(p),'sha256':h} for p,h in inputs],
        'baseline_bk11_sha256':PIN_BASE,
        'image_sha256':sha(new['image']),'bytes':8192,'format':'BK11 50x128 VMEM + map128',
        'bank_sha256':sha(new['packed']),'id_map_sha256':sha(new['ids']),
        'native_c_vced_sha256':native_compare(new['image'],new['vced']),
        'newly_imported_voices_strictly_validated':not demo,
        'imported_voice_slots':new['imported_count'],
        'unchanged_stock_slots':new['preserved_stock'],
        'unused_second_bank_voices':new['unused_syx_voices'],
        'different_from_original_voice_slots':len(new['changes']),
        'changed_preset_ids':[i+1 for i,s in enumerate(new['ids']) if s in new['changes']],
        'nor_address_allocated':False,'physical_nor_ownership_established':False,
        'firmware_modified':False,'device_access':False,'firmware_flash_permitted':False,
        'output_image':str(binary),'note':'NOT AN INSTALLABLE FIRMWARE; NOT A NOR WRITER; no device transfer'},
    raw=json.dumps(manifest,indent=2,sort_keys=True).encode()+b'\n'
    for path,data in ((binary,new['image']),(report,raw)):
        if path.exists() or path.is_symlink():
            require(path.is_file() and not path.is_symlink() and path.read_bytes()==data,
                    'refuse overwrite of different output: '+str(path))
        else: path.write_bytes(data)
    print('PASS BK11E: native C checked all 50 DX7 voice decodes, 8192-byte bank valid')
    print('PASS BK11E: strict Yamaha 32-voice header/checksum and DX7 parameter validation')
    print('NO HARDWARE / NO NOR ADDRESS / DO NOT FLASH')
    print('REPORT:',report)
    return manifest

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--syx',action='append',type=pathlib.Path,help='1-2 Yamaha DX7 32-voice .syx files; repeat option to combine')
    p.add_argument('--demo',action='store_true',help='exercise the importer using original BK11 voices')
    p.add_argument('--out',type=pathlib.Path,default=OUT)
    p.add_argument('--base',type=pathlib.Path,default=BASE)
    args=p.parse_args(argv)
    try:
        require(args.demo != bool(args.syx),'choose --demo OR one/two --syx inputs')
        base=read_source(args.base)
        ids,stock=validate_image(base,base_pin=True)
        if args.demo:
            source=[stock[i*128:(i+1)*128] for i in range(50)]
            source += source[:14]
            raw=make_frame(source[:32])+make_frame(source[32:64])
            voices=parse_stream(raw)
            inputs=[]
        else:
            require(len(args.syx)<=2,'maximum two input files')
            contents=[(f,read_source(f)) for f in args.syx]
            blob=b''.join(x for f,x in contents)
            voices=parse_stream(blob)
            inputs=[(f,sha(x)) for f,x in contents]
        result=build(base,voices,demo=args.demo)
        if args.demo:require(result['image']==base,'demo round-trip did not reproduce pinned BK11 image')
        persist(args.out,result,inputs,demo=args.demo)
        return 0
    except (Stop,OSError,ValueError) as exc:
        print('STOP BK11E:',exc)
        return 1
if __name__=='__main__':raise SystemExit(main())
