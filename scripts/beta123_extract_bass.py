#!/usr/bin/env python3
"""Extract EXACT 10 current FM811 algorithmic Bass sounds into NOR VCED data.

Regenerates pinned FM811 source without linking, compiles ONLY its existing
bass template and bb65_patch() with host C, executes for preset 0..9, and
verifies 10x155B output. Zero device/USB/updater access. No firmware image.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
PARENT_SHA='65266c4c7d6848cc74ddd466b459a75d687ebd9da593fda6f13985565df1d917'
OUT=Path('hardware/ac791n/build/beta123_bass_seed')
SEED='FM811_Bass10_Exact_VCED155_REVIEW_ONLY.bin'

class Stop(ValueError):pass

def need(ok,msg):
    if not ok:raise Stop('STOP Bass extraction: '+msg)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def extract_function(source, signature):
    need(source.count(signature)==1,'function anchor missing or nonunique')
    start=source.index(signature)
    brace=source.index('{',start+len(signature))
    depth=0
    for i in range(brace,len(source)):
        if source[i]=='{':depth+=1
        if source[i]=='}':
            depth-=1
            if depth==0:
                return source[start:i+1]
    raise Stop('unterminated Bass patch generator')

def source_parts(source):
    need(sha(source.encode())==PARENT_SHA,'not exact proven FM811 linked source')
    arr_pat=(r'static const uint8_t BB65_INIT_VCED\[155\]=\{'
             r'.*?\};')
    arr=re.findall(arr_pat,source,re.S)
    need(len(arr)==1,'exact Bass INIT VCED not found')
    vals=[int(n) for n in re.findall(r'\d+',arr[0].split('={',1)[1])]
    need(len(vals)==155 and all(0<=n<128 for n in vals),
         'exact Bass INIT VCED bytes missing')
    generator=extract_function(source,'static void bb65_patch(uint8_t patch[155])')
    need(generator.count('switch(bb65_preset)')==1 and
         all(generator.count(f'case {i}u:')==1 for i in range(10)),
         'not exactly ten Bass preset algorithms')
    m=re.findall(r'static const char \*const bb65_names\[BB689_PRESET_COUNT\]=\{(.*?)\};',source,re.S)
    need(len(m)==1,'ten named Bass presets missing')
    names=re.findall(r'"([^"]+)"',m[0])
    need(len(names)==10 and len(set(names))==10 and
         all(0<len(n)<=32 and n.isascii() for n in names),
         'unexpected Bass preset labels')
    # The hardware Bass generator unconditionally calls the existing
    # operator-edit route. Those edits are all 0xFF (UNSET) for the factory
    # starting bank. Compile the ORIGINAL helper functions rather than
    # quietly deleting/stubbing the call.
    need(source.count('#define BB691_FIELDS 26u')==1 and
         source.count('#define BB691_UNSET 255u')==1,
         'Bass operator edit fields/defaults unexpectedly changed')
    edits=extract_function(source,
                           'static void bb691_apply(uint8_t patch[155],const uint8_t edits[BB691_FIELDS])')
    bass_edits=extract_function(source,
                           'static void bb691_apply_bass(uint8_t patch[155],uint32_t preset)')
    need(generator.count('bb691_apply_bass(patch,(uint32_t)bb65_preset);')==1,
         'Bass factory generator edit hook unexpectedly changed')
    need(edits.count('if(value!=BB691_UNSET)')==1 and
         bass_edits.count('bb691_bass_edits[preset]')==1,
         'Bass edit helper is no longer a no-op when edits are unset')
    return arr[0],generator,names,edits,bass_edits

def compile_voices(array,fn,edits,bass_edits):
    cc=shutil.which('clang') or shutil.which('cc') or shutil.which('gcc')
    need(cc is not None,'host C compiler unavailable')
    code=('#include <stdint.h>\n#include <stdio.h>\n'
          'static uint8_t bb65_preset;\n'
          '#define BB691_FIELDS 26u\n#define BB691_UNSET 255u\n'
          'static uint8_t bb691_bass_edits[10u][BB691_FIELDS];\n'
          +array+'\n'+edits+'\n'+bass_edits+'\n'+fn+'\n'
          'int main(void){uint8_t patch[155];unsigned i,j;'
          'for(i=0;i<10u;i++)for(j=0;j<BB691_FIELDS;j++)'
          'bb691_bass_edits[i][j]=BB691_UNSET;'
          'for(i=0;i<10u;i++){bb65_preset=(uint8_t)i;bb65_patch(patch);'
          'if(fwrite(patch,1u,155u,stdout)!=155u)return 2;}'
          'return fflush(stdout)==0?0:3;}\n')
    with tempfile.TemporaryDirectory(prefix='bboy-bass-native-') as tmp:
        src=Path(tmp)/'bass.c'
        dst=Path(tmp)/'bass'
        src.write_text(code)
        built=subprocess.run([cc,'-std=c11','-O0','-Wall','-Wextra','-Werror',
                              str(src),'-o',str(dst)],
                             capture_output=True,text=True,timeout=45)
        need(built.returncode==0,'host Bass compile failed: '+built.stderr[-1200:])
        raw=subprocess.run([str(dst)],capture_output=True,timeout=15)
        need(raw.returncode==0 and len(raw.stdout)==1550 and not raw.stderr,
             'native Bass generator output invalid')
        return raw.stdout

def build(root=ROOT):
    root=Path(root).resolve()
    sys.path.insert(0,str(root/'scripts'))
    sys.path.insert(0,str(root/'companion'))
    import beta101_firmware_link as parent
    import bboy_beta123_bass_bank as bank
    parent.build(root,False)
    base=(root/'hardware/ac791n/build/beta101_recovery/'
          'BBOY_Beta_1_0_1_FM811_SOURCE_ONLY.c')
    need(base.is_file() and not base.is_symlink(),'FM811 source missing')
    source=base.read_text(encoding='utf-8')
    array,fn,names,edit_fn,bass_edit_fn=source_parts(source)
    original=compile_voices(array,fn,edit_fn,bass_edit_fn)
    voices=[]
    for i in range(10):
        raw=bytearray(original[i*155:(i+1)*155])
        need(bank.inspect_vced(raw)==raw,'generated Bass voice invalid')
        raw[145:155]=names[i][:10].encode('ascii').ljust(10,b' ')
        bank.inspect_vced(raw)
        voices.append(bytes(raw))
    out=root/OUT
    need(not out.is_symlink(),'refusing symlinked output folder')
    out.mkdir(parents=True,exist_ok=True)
    dest=out/SEED
    need(not dest.is_symlink(),'refusing symlinked Bass seed')
    data=b''.join(voices)
    dest.write_bytes(data)
    need(dest.read_bytes()==data,'Bass seed write verification failed')
    report={
        'status':'PINNED FM811 TEN BASS PRESETS EXTRACTED — OFFLINE ONLY',
        'firmware_source_sha256':PARENT_SHA,'voices':10,'vced_bytes_per_voice':155,
        'source_audio_parameter_bytes_sha256':sha(original),
        'bass_seed_bytes':len(data),'bass_seed_sha256':sha(data),
        'bass_names':names,'no_new_nor_allocation':True,
        'device_access':False,'firmware_modified':False,'flash_approved':False}
    (out/'Bass10_Seed_Report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS: extracted 10 FM811 Bass presets as exact 155-byte VCED voice data')
    print('SHA-256:',report['bass_seed_sha256'])
    print('VOICE BANK:',dest)
    print('NO DEVICE/FLASH ACTIVITY')
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path,default=ROOT)
    args=ap.parse_args()
    try:
        build(args.repo)
        return 0
    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as e:
        print('STOP Bass extraction:',e,file=sys.stderr)
        return 1

if __name__=='__main__':
    raise SystemExit(main())
