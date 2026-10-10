#!/usr/bin/env python3
"""Repair Beta 5.5 standalone C test mocks after FIX4 restored its audio buses.

TEST ONLY: updates tests/test_beta55_voice_engine.py. Never changes the firmware,
hardware build scripts, source synthesizer, rollback image or flash package.
"""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import shutil
import stat
import tempfile

ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'tests/test_beta55_voice_engine.py'
BACKUP=ROOT/'tests/test_beta55_voice_engine.py.before_fix4_testfix'

OLD = '''static void bb_msfa_voice_compute(bb_msfa_voice_t *v,int32_t out[BB_MSFA_N]){
 for(unsigned i=0;i<BB_MSFA_N;i++)out[i]=v->sample;
}
''' + "''' + c['VOICE_GLOBALS']"
NEW = '''static void bb_msfa_voice_compute(bb_msfa_voice_t *v,int32_t out[BB_MSFA_N]){
 for(unsigned i=0;i<BB_MSFA_N;i++)out[i]=v->sample;
}
/* FIX4 restored these live post-FM audio buses. Neutral host fakes keep the
 * allocator/render test focused on voices; FM gain matches the real 65% default. */
static int32_t bb53_gain_i32(int32_t s,uint32_t channel){
 assert(channel==3u);return (int32_t)(((int64_t)s*65LL)/100LL);
}
static int32_t bb_sample_mix_one(int32_t s){return s;}
static int32_t bb440_click_mix_one(int32_t s){return s;}
static int32_t bb_chop_mix_one(int32_t s){return s;}
static int32_t bb40_preview_mix_one(int32_t s){return s;}
static int32_t bb_clip24(int32_t s){
 if(s>0x7fffff)return 0x7fffff;
 if(s<(-0x800000))return -0x800000;
 return s;
}
''' + "''' + c['VOICE_GLOBALS']"
OLD_EXPECT='assert(out[0]==6000000 && out[1]==6000000);'
NEW_EXPECT='assert(out[0]==3900000 && out[1]==3900000); /* 6m x 65% FM gain */'
OLD_FOUR='assert(out[0]>=0 && out[0]<=0x7fffff);'
NEW_FOUR='assert(out[0]==5200000 && out[1]==5200000); /* 16m / 2 x 65% */'


def patch(s:str)->str:
    if s.count(OLD)!=1 or s.count(OLD_EXPECT)!=1 or s.count(OLD_FOUR)!=1:
        raise SystemExit('STOP: unexpected original Beta55 host voice test; left unchanged')
    if "('VOICE_GLOBALS','POLY_OFF','POLY_KEYS','PRIORITY','FM_RENDER')" not in s:
        raise SystemExit('STOP: Beta55 test is no longer extracting the real engine')
    result=s.replace(OLD,NEW,1).replace(OLD_EXPECT,NEW_EXPECT,1).replace(OLD_FOUR,NEW_FOUR,1)
    compile(result,str(TARGET),'exec')
    return result


def main()->None:
    if not TARGET.is_file():raise SystemExit('STOP: original four-voice host test missing')
    old=TARGET.read_bytes();s=old.decode('utf-8')
    if s.count(NEW)==1 and s.count(NEW_EXPECT)==1 and s.count(NEW_FOUR)==1:
        print('Beta55 FIX4 test harness already updated; unchanged')
        return
    changed=patch(s).encode('utf-8')
    if BACKUP.is_file():
        if BACKUP.read_bytes()!=old:
            raise SystemExit('STOP: conflicting original harness backup; left unchanged')
    else:shutil.copy2(TARGET,BACKUP)
    temp=None
    try:
        with tempfile.NamedTemporaryFile(dir=TARGET.parent,delete=False,prefix='.bb55_voice_fix_') as f:
            f.write(changed);temp=Path(f.name)
        os.chmod(temp,stat.S_IMODE(TARGET.stat().st_mode))
        os.replace(temp,TARGET)
    finally:
        if temp:temp.unlink(missing_ok=True)
    print('Beta55 FIX4 host test harness updated (test-only).')
    print('Original test backed up at tests/test_beta55_voice_engine.py.before_fix4_testfix')
    print('Firmware/source/builder/preflight files untouched. No need to rebuild the FWSC.')


if __name__=='__main__':main()
