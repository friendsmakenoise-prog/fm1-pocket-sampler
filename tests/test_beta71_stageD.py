"""Offline-only Stage D tests. Never flashes or accesses hardware."""
import hashlib, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta71_stage_d_controls as ctl
import beta71_stage_d_finalize as final
import beta71_ram_controls as previous

class StageDMusicalRAMTests(unittest.TestCase):
    def test_stage_c_parent_matches_pinned(self):
        self.assertEqual(previous.PINNED_SOURCE_SHA,ctl.PINNED_SOURCE_SHA)
        self.assertEqual(previous.PINNED_PATCHED_SHA,ctl.STAGE_C_PATCHED_SHA)
        self.assertEqual(final.SOURCE_ID,'FM-1_994')
        self.assertEqual(final.TARGET_ID,'FM-1_999')

    def test_known_good_998_checksum_contract(self):
        self.assertEqual(ctl.PINNED_997_FW_SHA,'04b94a20461eddfa1bf60afccd3b63e50385d0a4fa15599d1f82c24ed865dba6')
        self.assertEqual(ctl.BANK_997_SHA,previous.BANK_997_SHA)
        p=ROOT/'hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc'
        if not p.is_file():self.skipTest('hardware-tested 998 is not locally present')
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),ctl.PINNED_997_FW_SHA)
        app=final.inspect(p.read_bytes(),'FM-1_998')[-1]
        bank=b''.join(app[final.REFERENCE_998_OFFSETS[ch]:final.REFERENCE_998_OFFSETS[ch]+76800] for ch in 'ABC')
        self.assertEqual(hashlib.sha256(bank).hexdigest(),ctl.BANK_997_SHA)
        misplaced=b''.join(app[final.OFFSETS[ch]:final.OFFSETS[ch]+76800] for ch in 'ABC')
        self.assertNotEqual(hashlib.sha256(misplaced).hexdigest(),ctl.BANK_997_SHA)

    def test_source_patch_exact_pinned_or_previously_generated(self):
        p=ROOT/'hardware/ac791n/build/beta43_src/bboy_beta43.c'
        if not p.is_file():self.skipTest('Mac-generated source not available')
        raw=p.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        if digest==ctl.PINNED_SOURCE_SHA:
            out=ctl.patch(raw.decode('utf-8'))
        elif digest==ctl.STAGE_C_PATCHED_SHA:
            # Before a fresh build, previous Stage C output is expected.
            self.assertIn(previous.MARKER,raw.decode('utf-8'))
            self.assertNotIn('#include "bb71_stage_d.c"',raw.decode('utf-8'))
            return
        elif digest==self.stage_d_pinned_source_sha():
            self.assertIn('#include "bb71_stage_d.c"',raw.decode('utf-8'))
            return
        elif digest=='1cc81bbcabdbdfc8e146324ab295ba55e1b12f6e3f9df9eef5ee1976a294b840':
            # Exact, source-diff-auditable Stage G extends this generated source.
            self.assertIn('#include "bb71_stage_d.c"',raw.decode('utf-8'))
            self.assertIn('#include "bb71g_gap_read.c"',raw.decode('utf-8'))
            return
        else:
            self.fail('STOP: generated source differs from pinned Stage B/C/D/G variants')
        self.assertEqual(hashlib.sha256(out.encode()).hexdigest(),self.stage_d_pinned_source_sha())
        self.assertIn('#include "bb71_stage_d.c"',out)
        self.assertIn('bb71_home_rec_controls(p,r,now,notes);',out)
        self.assertEqual(raw,p.read_bytes())

    @staticmethod
    def stage_d_pinned_source_sha():
        return 'c18ec21e2776f301e07952120612e5399c6fd04937e8dfe3d8eb4d37e7c68068'

    def test_refuse_unknown_source(self):
        with self.assertRaisesRegex(ValueError,'STOP'):ctl.patch('not an authorised generated hardware source')

    def test_format_8192_byte_capacity(self):
        fmt=(ROOT/'hardware/ac791n/project/bb71_project_format.h').read_text()
        self.assertIn('#define BB71_MAX_RECORD_BYTES 8192u',fmt)
        self.assertIn('#define BB71_BANK_SHA_BYTES 32u',fmt)

    def test_stage_d_not_any_flash_primitive(self):
        s=(ROOT/'hardware/ac791n/project/bb71_stage_d.c').read_text()
        for forbidden in ('ota_write(', 'ota_erase(', 'fl_write(', 'fl_erase(', 'flash_write(', 'flash_erase(', 'ota_prog(', '#include <string.h>'):
            self.assertNotIn(forbidden,s)
        self.assertIn('BB71D_DRUM_MAX_HITS 512u',s)
        self.assertIn('BB71D_SEQ_FIELDS',s)
        self.assertIn('bb71d_validate_drum',s)
        self.assertIn('bb71d_validate_sample',s)
        self.assertIn('bb71_snapshot_allowed(notes)',s)

    def test_freestanding_host_musical_roundtrip(self):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:self.skipTest('No host C compiler')
        with tempfile.TemporaryDirectory() as tmp:
            program=Path(tmp)/'stage_d_host'
            cmd=[cc,'-std=c11','-O2','-Wall','-Wextra','-Werror',
                 '-ffreestanding','-fno-builtin',
                 '-I'+str(ROOT/'hardware/ac791n/project'),
                 str(ROOT/'tests/beta71_stage_d_host.c'),'-o',str(program)]
            res=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(res.returncode,0,res.stdout+res.stderr)
            result=subprocess.run([str(program)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,
              'host return '+str(result.returncode)+'\n'+result.stdout+result.stderr)

    def test_zero_write_builder_contract(self):
        s=(ROOT/'hardware/ac791n/tools/build_beta71_stage_d.py').read_text()
        self.assertIn('ORIG_MATERIALISE',s)
        self.assertIn('ctl.PINNED_SOURCE_SHA',s)
        self.assertIn('review',s.lower())
        self.assertNotIn('mupgrade',s.lower())
        self.assertNotIn('flash_device',s.lower())

    def test_reference_rejects_previous_candidate_as_compiled_stage_d(self):
        ref=ROOT/'hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc'
        compiled=ROOT/'hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc'
        if not ref.is_file() or not compiled.is_file():
            self.skipTest('Both Mac binary inputs not present')
        # Only meaningful when the compiled intermediate still has Stage C.
        app=final.inspect(compiled.read_bytes(),'FM-1_994')[-1]
        if ctl.MARKER.encode() in app:self.skipTest('Already Stage D linked')
        with self.assertRaisesRegex(ValueError,'linked RAM SAVE marker missing'):
            final.package(compiled.read_bytes(),ref.read_bytes())

    def test_copies_user_samples_not_test_sources(self):
        s=(ROOT/'hardware/ac791n/tools/beta71_stage_d_finalize.py').read_text()
        self.assertIn('locate_legacy_bank(app)',s)
        self.assertIn('sha(newbank)==ctl.BANK_997_SHA',s)
        self.assertIn('compiled_offsets',s)
        self.assertIn('protected outer payload',s)
        self.assertNotIn('ota_erase(',s)

if __name__=='__main__':unittest.main()
