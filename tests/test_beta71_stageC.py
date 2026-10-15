"""Offline Stage C controls. Never builds/installs firmware in tests."""
import hashlib,importlib.util,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta71_ram_controls as ctl
import beta71_finalize_candidate as final

class StageCReviewTests(unittest.TestCase):
    def test_pinned_source_patch(self):
        p=ROOT/'hardware/ac791n/build/beta43_src/bboy_beta43.c'
        if not p.exists():self.skipTest('Generated Mac source not present in test container')
        orig=p.read_bytes()
        digest=hashlib.sha256(orig).hexdigest()
        if digest==ctl.PINNED_SOURCE_SHA:
            out=ctl.patch(orig.decode())
        elif digest==ctl.PINNED_PATCHED_SHA:
            # Previous Stage C build leaves the exact generated build artifact.
            out=orig.decode()
        elif digest in ('c18ec21e2776f301e07952120612e5399c6fd04937e8dfe3d8eb4d37e7c68068',
                        '1cc81bbcabdbdfc8e146324ab295ba55e1b12f6e3f9df9eef5ee1976a294b840'):
            # Independently pinned Stage D and Stage G generated C are also valid.
            # They are extensions of Stage C, not an invitation to trust any C.
            out=orig.decode()
            self.assertIn('#include "bb71_stage_d.c"',out)
            if digest.startswith('1cc81b'):
                self.assertIn('#include "bb71g_gap_read.c"',out)
        else:
            self.fail('STOP: source not an exact pinned Stage B, C, D, or G build')
        self.assertEqual(out.count(ctl.MARKER),1)
        self.assertIn('bb71_home_rec_controls(p,r,now,notes);',out)
        self.assertEqual(hashlib.sha256(out.encode()).hexdigest(),
                         ctl.PINNED_PATCHED_SHA if digest==ctl.PINNED_SOURCE_SHA else digest)
        self.assertEqual(p.read_bytes(),orig)
    def test_refuse_unknown_source(self):
        with self.assertRaisesRegex(ValueError,'STOP'):ctl.patch('not original source')
    def test_refuse_unknown_bank(self):
        self.assertEqual(len(ctl.BANK_997_BYTES),32)
        self.assertNotEqual(ctl.BANK_997_SHA,'0'*64)
        with self.assertRaisesRegex(ValueError,'STOP'):ctl.patch('not original source','0'*64)
    def test_no_flash_writes_and_RAM_only(self):
        code=ctl.INSERT
        for x in ('fl_write(', 'fl_erase(', 'ota_prog(', 'ota_erase(', 'flash_write(', 'flash_erase('):
            self.assertNotIn(x,code)
        self.assertIn('bb71_decode(',code)
        self.assertIn('BB71_REC_HOLD_MS 900u',code)
        self.assertIn('bb71_snapshot_allowed',code)
        self.assertIn('!bb440_recording_active',code)
    def test_no_libc_string_dependency(self):
        core=(ROOT/'hardware/ac791n/project/bb71_project_format.c').read_text()
        runtime=ctl.INSERT
        self.assertNotIn('#include <string.h>',core)
        self.assertNotIn('memcpy(',core+runtime)
        self.assertNotIn('memcmp(',core+runtime)
        self.assertIn('static void bb71_copy_bytes(',core)
        self.assertIn('static int bb71_equal_bytes(',core)
        self.assertIn('bb71_copy_bytes(bb430_seq_event',runtime)

    def test_freestanding_compile_without_system_libc_headers(self):
        clang=shutil.which('clang')
        if not clang:self.skipTest('clang not available')
        resource=subprocess.run([clang,'-print-resource-dir'],capture_output=True,text=True)
        self.assertEqual(resource.returncode,0,resource.stderr)
        include=Path(resource.stdout.strip())/'include'
        self.assertTrue(include.is_dir(),'Clang builtin headers unavailable')
        with tempfile.TemporaryDirectory() as td:
            obj=Path(td)/'bb71_freestanding.o'
            cmd=[clang,'-std=c99','-Wall','-Wextra','-Werror','-O2',
                 '-ffreestanding','-fno-builtin','-nostdinc','-isystem',str(include),
                 '-c',str(ROOT/'hardware/ac791n/project/bb71_project_format.c'),'-o',str(obj)]
            result=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            nm=shutil.which('nm')
            if nm:
                syms=subprocess.run([nm,'-u',str(obj)],capture_output=True,text=True)
                if syms.returncode==0:
                    self.assertNotIn('memcpy',syms.stdout)
                    self.assertNotIn('memcmp',syms.stdout)

    def test_host_compiles_record_format(self):
        compiler=shutil.which('cc') or shutil.which('clang')
        if not compiler:self.skipTest('host compiler not available')
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'format_test'
            task=subprocess.run([compiler,'-std=c99','-Wall','-Wextra','-Werror','-pedantic','-O2',
                 str(ROOT/'hardware/ac791n/project/bb71_project_format.c'),str(ROOT/'tests/test_beta71_stageC_format.c'),'-o',str(out)],capture_output=True,text=True)
            self.assertEqual(task.returncode,0,task.stderr)
            run=subprocess.run([str(out)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertIn('TEST PASS',run.stdout)
    def test_exact_997_input_when_present(self):
        p=Path.home()/'Documents/FM1 B-Boy/Firmware Updates/FM1_BBoy_CustomROM_FM-1_997_ABC.fwsc'
        if not p.exists():self.skipTest('Mac reference file not present')
        raw=p.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),ctl.PINNED_997_FW_SHA)
        _,e,r,j,a=final.inspect(raw,'FM-1_997')
        bank=b''.join(a[final.OFFSETS[ch]:final.OFFSETS[ch]+76800] for ch in 'ABC')
        self.assertEqual(hashlib.sha256(bank).hexdigest(),ctl.BANK_997_SHA)
    def test_legacy_bank_locator_rejects_corruption_and_moves(self):
        # Synthetic assets: exercise the exact signature/full digest logic,
        # without requiring any private sample file in the user's Git repo.
        import beta71_finalize_candidate as fin
        import random
        rng=random.Random(71)
        fragments={c:bytes(rng.randrange(256) for _ in range(fin.fw.SAMPLE_SIZE)) for c in 'ABC'}
        original=fin.LEGACY_SAMPLE_SIGNATURES
        original_joined=fin.ORIGINAL_SAMPLES_SHA
        try:
            fin.LEGACY_SAMPLE_SIGNATURES={
                c:(1024,fragments[c][1024:1088],hashlib.sha256(fragments[c]).hexdigest())
                for c in 'ABC'}
            first=fin.OFFSETS['A']+4096
            app=bytearray(b'\xFF' * fin.fw.APP_SLOT)
            for j,c in enumerate('ABC'):
                pos=first+j*fin.fw.SAMPLE_SIZE
                app[pos:pos+fin.fw.SAMPLE_SIZE]=fragments[c]
            # A synthetic joined digest exercises relocation success; the
            # production pinned digest is never replaced outside this test.
            bank=bytes(app[first:first+3*fin.fw.SAMPLE_SIZE])
            fin.ORIGINAL_SAMPLES_SHA=hashlib.sha256(bank).hexdigest()
            self.assertEqual(fin.locate_legacy_bank(bytes(app)),{
                c:first+j*fin.fw.SAMPLE_SIZE for j,c in enumerate('ABC')})
            app[first+2048]^=1
            with self.assertRaisesRegex(ValueError,'whole-bank digest differs'):
                fin.locate_legacy_bank(bytes(app))
        finally:
            fin.ORIGINAL_SAMPLES_SHA=original_joined
            fin.LEGACY_SAMPLE_SIGNATURES=original

    def test_verified_original_bank_relocation_when_present(self):
        p=ROOT/'hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc'
        if not p.exists():self.skipTest('compiled FWSC not on this host')
        try:
            app=final.inspect(p.read_bytes(),'FM-1_994')[-1]
        except Exception as exc:
            self.fail('STOP: unreadable compiled firmware: '+str(exc))
        if ctl.MARKER.encode() not in app:self.skipTest('not a Stage C compiled app')
        offsets=final.locate_legacy_bank(app)
        self.assertEqual(set(offsets),set('ABC'))

    def test_reject_link_without_new_code(self):
        p=ROOT/'hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc'
        ref=Path.home()/'Documents/FM1 B-Boy/Firmware Updates/FM1_BBoy_CustomROM_FM-1_997_ABC.fwsc'
        if not p.exists() or not ref.exists():self.skipTest('Reference binaries absent')
        if ctl.MARKER.encode() in final.inspect(p.read_bytes(),'FM-1_994')[4]:
            self.skipTest('User has already generated Stage C compiled candidate')
        with self.assertRaisesRegex(ValueError,'linked RAM SAVE marker missing'):
            final.package(p.read_bytes(),ref.read_bytes())

if __name__=='__main__':unittest.main()
