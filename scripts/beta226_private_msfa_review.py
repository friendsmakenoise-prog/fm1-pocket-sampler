#!/usr/bin/env python3
"""B226: pinned MSFA private-scratch proof; no firmware link or hardware access."""
import argparse, hashlib, json, os, struct, subprocess, tempfile, zipfile, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
GEN=BUILD/'beta43_src'
ZIP='B226_Generated_MSFA_Source_REVIEW_ONLY.zip'
ZIP_SHA='d4ba142dda6df3b933995bc9d3f00d1234e243440853ad96f79c7890f9384501'
CORE_SHA='5cdcd52868e6091de1d552f09d856e01241be7e2299661ecdd5d1d21e889e81e'
HEADER_SHA='a2c493b523d71fc35afa32af114677cc32a983f5b427a2df9e6de1dd999f0a97'
TABLE_SHA='e19700923aac24b02b354a3efea14f357df017b97474da31a499e27566bcd954'
OBJ_SHA='54d5cdfda4e14186a5d0426290dd3257a1ae9faab7ad55f11428a5af658d9a09'
NEW_CORE_SHA='3a214d416d978b7bc8164ab6c5d2ff656ca58e46cb5ba4edd7da538fd994a542'
NEW_HEADER_SHA='fbcde58badd449d97c85879160edafc3b862a9fe161ef71f741078c5ee4a6a7f'
NAMES=('bb_msfa_voice_init','bb_msfa_voice_keyup','bb_msfa_voice_active','bb_msfa_voice_compute','bb_msfa_algorithm_is_carrier','bb_msfa_gain_step','bb_msfa_osc_logfreq')
def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError('STOP B226 '+msg)
def replace(s,old,new):
    need(s.count(old)==1,'source anchor '+old[:90])
    return s.replace(old,new,1)
def transform(c,h):
    need(sha(c.encode())==CORE_SHA and sha(h.encode())==HEADER_SHA,'source pin')
    h=replace(h,'void bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N]);','''typedef struct { int32_t bus1[BB_MSFA_N], bus2[BB_MSFA_N]; } bb_msfa_scratch_t;
/* Caller owns scratch, voice and output; all three must be disjoint from other jobs. */
void bb_msfa_voice_compute_private(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N], bb_msfa_scratch_t *scratch);
void bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N]);''')
    c=replace(c,'static int32_t bb_bus1[BB_MSFA_N];\nstatic int32_t bb_bus2[BB_MSFA_N];','static bb_msfa_scratch_t bb_serial_scratch;')
    c=replace(c,'int32_t fb_buf[2], int feedback_shift)\n{','int32_t fb_buf[2], int feedback_shift, bb_msfa_scratch_t *scratch)\n{')
    c=c.replace('bb_bus1','scratch->bus1').replace('bb_bus2','scratch->bus2')
    c=replace(c,'void bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N])','void bb_msfa_voice_compute_private(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N], bb_msfa_scratch_t *scratch)')
    c=replace(c,'bb_core_render(out, v->op, v->algorithm, v->fb_buf, fb_shift);','bb_core_render(out, v->op, v->algorithm, v->fb_buf, fb_shift, scratch);')
    c+='\nvoid bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N])\n{\n    bb_msfa_voice_compute_private(v, out, &bb_serial_scratch);\n}\n'
    need(sha(c.encode())==NEW_CORE_SHA and sha(h.encode())==NEW_HEADER_SHA,'candidate pin')
    return c,h
def pitch_header(raw):
    # Only used for host testing, because B226 export omitted the pitch header.
    # Recover exact constants from the pinned original target object.
    need(raw[:6]==b'\x7fELF\x01\x01' and sha(raw)==OBJ_SHA,'object pin')
    off=struct.unpack_from('<I',raw,32)[0];size,count,idx=struct.unpack_from('<HHH',raw,46)
    need(size==40 and 0<idx<count and off+size*count<=len(raw),'ELF sections')
    rows=[struct.unpack_from('<10I',raw,off+i*size) for i in range(count)]
    r=rows[idx];names=raw[r[4]:r[4]+r[5]]
    def sec(n):return next(r for r in rows if names[r[0]:].split(b'\0')[0].decode()==n)
    sy=sec('.symtab');st=rows[sy[6]];strings=raw[st[4]:st[4]+st[5]]
    def ints(name,count):
        matches=[(v,z,k) for n,v,z,info,other,k in struct.iter_unpack('<IIIBBH',raw[sy[4]:sy[4]+sy[5]]) if strings[n:].split(b'\0')[0].decode()==name]
        need(len(matches)==1,'pitch symbol '+name)
        v,z,k=matches[0];r=rows[k];o=r[4]+v-r[3]
        need(z==count*4 and 0<=o<=len(raw)-z,'pitch table size')
        return struct.unpack('<'+'i'*count,raw[o:o+z])
    fine=ints('BB_MSFA_FINE_LOG',100);det=ints('BB_MSFA_RATIO_DETUNE',128*15)
    return 'static const int32_t BB_MSFA_FINE_LOG[100]={'+','.join(map(str,fine))+'};\nstatic const int32_t BB_MSFA_RATIO_DETUNE[128][15]={'+','.join('{'+','.join(map(str,det[i:i+15]))+'}' for i in range(0,len(det),15))+'};\n'
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archive',type=Path,default=BUILD/ZIP)
    ap.add_argument('--native-object-review',action='store_true')
    args=ap.parse_args()
    try:
        raw=args.archive.read_bytes();need(sha(raw)==ZIP_SHA,'exact export ZIP')
        with zipfile.ZipFile(args.archive) as z:
            need(z.testzip() is None,'ZIP CRC')
            files={n:z.read(n) for n in ('bboy_msfa_core.c','bboy_msfa_core.h','bboy_msfa_tables.h','B217_bboy_msfa_core.o','B224_bboy_msfa_core.o')}
        c,h,t,obj,other=files.values()
        need(sha(t)==TABLE_SHA and sha(obj)==OBJ_SHA and obj==other,'table/object drift')
        newc,newh=transform(c.decode(),h.decode())
        with tempfile.TemporaryDirectory(prefix='b226-host-') as tmp:
            d=Path(tmp)
            for n,v in [('bboy_msfa_core.c',c),('bboy_msfa_core.h',newh.encode()),('bboy_msfa_tables.h',t),('bboy_msfa_pitch_tables.h',pitch_header(obj).encode()),('candidate.c',newc.encode())]:(d/n).write_bytes(v)
            (d/'test.c').write_bytes((ROOT/'tests/beta124/b226_private_msfa_host.c').read_bytes())
            cc=os.environ.get('CC','cc')
            flags=[cc,'-std=c11','-O2','-fwrapv']
            subprocess.run(flags+['-D'+n+'=ref_'+n for n in NAMES]+['-c',str(d/'bboy_msfa_core.c'),'-o',str(d/'ref.o')],check=True)
            subprocess.run(flags+['-c',str(d/'candidate.c'),'-o',str(d/'candidate.o')],check=True)
            subprocess.run(flags+['-pthread',str(d/'test.c'),str(d/'ref.o'),str(d/'candidate.o'),'-o',str(d/'test')],check=True)
            subprocess.run([str(d/'test')],check=True)
        if not args.native_object_review:return 0
        # Compile baseline at ORIGINAL source path, candidate in isolated directory.
        # Never alter generated build inputs, linker, installed firmware or hardware.
        for n,v in [('bboy_msfa_core.c',c),('bboy_msfa_core.h',h),('bboy_msfa_tables.h',t)]:
            need((GEN/n).read_bytes()==v,'generated input drift '+n)
        pitch=(GEN/'bboy_msfa_pitch_tables.h').read_bytes()
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
        import build_beta01 as base
        hal=ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/hal'
        srcdir=ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/src'
        project=ROOT/'hardware/ac791n/project'
        flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function']+['-I'+str(x.relative_to(ROOT)) for x in (hal,srcdir,GEN,project)]
        with tempfile.TemporaryDirectory(prefix='b226-native-',dir=BUILD) as tmp:
            d=Path(tmp)
            for n,v in [('bboy_msfa_core.c',newc.encode()),('bboy_msfa_core.h',newh.encode()),('bboy_msfa_tables.h',t),('bboy_msfa_pitch_tables.h',pitch)]:(d/n).write_bytes(v)
            baseline=d/'baseline.o';candidate=d/'candidate.o'
            base.tc('cc',*flags,'-I'+str(d.relative_to(ROOT)),'-c',GEN/'bboy_msfa_core.c','-o',baseline)
            baseline_raw=baseline.read_bytes()
            matched=baseline_raw==obj
            print('BASELINE OBJECT EXACT:',matched,flush=True)
            base.tc('cc',*flags,'-I'+str(d.relative_to(ROOT)),'-c',d/'bboy_msfa_core.c','-o',candidate)
            payload={'baseline.o':baseline_raw,'candidate.o':candidate.read_bytes(),'bboy_msfa_core.c':newc.encode(),'bboy_msfa_core.h':newh.encode(),'bboy_msfa_pitch_tables.h':pitch}
            for label,o in [('baseline',baseline),('candidate',candidate)]:
                for suffix,flags2 in [('sections',('-h',)),('symbols',('-t',)),('disassembly',('-d',))]:
                    payload[label+'_'+suffix+'.txt']=base.tc('common/bin/objdump',*flags2,o).encode()
            payload['receipt.json']=(json.dumps({'baseline_object_exact':matched,'host_test_pass':True,'device_access':False,'firmware_linked':False,'sha256':{n:sha(v) for n,v in payload.items()}},indent=2)+'\n').encode()
            out=BUILD/'B226_Private_MSFA_Object_REVIEW_ONLY.zip'
            if out.exists():
                with zipfile.ZipFile(out) as z:
                    need(z.testzip() is None and set(z.namelist())==set(payload) and all(z.read(n)==v for n,v in payload.items()),'existing export differs; preserve it first')
            else:
                with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED) as z:
                    for n,v in payload.items():z.writestr(n,v)
            print('UPLOAD:',out)
            print('NO FIRMWARE / NO DEVICE ACCESS / DO NOT FLASH')
            return 0 if matched else 1
    except (OSError,RuntimeError,ValueError,zipfile.BadZipFile,subprocess.CalledProcessError) as e:
        print('STOP:',e,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
