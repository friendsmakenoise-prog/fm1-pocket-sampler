"""Stage G offline safety. No MIDI/USB contact or firmware flashing."""
import hashlib,importlib.util,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta71_stage_g_controls as ctl
import beta71_stage_g_host_read as host
import beta71_stage_d_finalize as formatter

class StageGReadOnlySafety(unittest.TestCase):
    def test_exact_baseline_pinned(self):
        self.assertEqual(ctl.REFERENCE_999_SHA,'7bbb7179c472e18cbcfe58a3985d2e28de78c499f0e53613f33304125077231c')
        self.assertEqual(ctl.REFERENCE_BANK_SHA,'d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4')
        p=ROOT/'hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc'
        if p.exists():
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),ctl.REFERENCE_999_SHA)
            app=formatter.inspect(p.read_bytes(),'FM-1_999')[-1]
            bank=b''.join(app[x:x+76800] for x in (0x463fb,0x58ffb,0x6bbfb))
            self.assertEqual(hashlib.sha256(bank).hexdigest(),ctl.REFERENCE_BANK_SHA)

    def test_identity_offline_not_device_acceptance(self):
        self.assertEqual(ctl.PROPOSED_ID,'FM-1_750')
        self.assertRegex(ctl.PROPOSED_ID,r'^FM-1_[0-9]{3}$')
        self.assertNotEqual(int(ctl.PROPOSED_ID[-3:]),999)
        # Important: THIS test cannot establish M-UPGRADE or device accepts 750.
        s=(TOOLS/'build_beta71_stage_g.py').read_text()
        self.assertIn('VERSION COMPATIBILITY',s)
        self.assertIn('REVIEW ONLY',s)

    def test_exact_source_patch_is_only_g_read_service(self):
        candidates=[ROOT/'hardware/ac791n/build/beta43_src/bboy_beta43.c',ROOT/'original_994.c']
        original=next((p for p in candidates if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest()==ctl.stage_d.PINNED_SOURCE_SHA),None)
        if original is None:
            # Production Mac often has generated Stage D C from the previous build.
            already=ROOT/'hardware/ac791n/build/beta43_src/bboy_beta43.c'
            if already.exists():
                v=hashlib.sha256(already.read_bytes()).hexdigest()
                self.assertIn(v, (ctl.STAGE_D_SOURCE_SHA, '1cc81bbcabdbdfc8e146324ab295ba55e1b12f6e3f9df9eef5ee1976a294b840'))
            return
        raw=original.read_text();d=ctl.stage_d.patch(raw);g=ctl.patch(raw)
        self.assertEqual(hashlib.sha256(d.encode()).hexdigest(),ctl.STAGE_D_SOURCE_SHA)
        self.assertEqual(hashlib.sha256(g.encode()).hexdigest(),'1cc81bbcabdbdfc8e146324ab295ba55e1b12f6e3f9df9eef5ee1976a294b840')
        self.assertEqual(g.count(ctl.GUARD),1)
        self.assertIn(ctl.DISPATCH_NEW,g)
        reconstructed=g.replace('static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void);\n','',1).replace('#include "bb71g_gap_read.c"\n','',1).replace(ctl.DISPATCH_NEW,ctl.DISPATCH_OLD,1)
        self.assertEqual(d,reconstructed)

    def test_legacy_validation_shadows_only_exact_stage_g_source(self):
        original=(ROOT/'hardware/ac791n/build/beta43_src/bboy_beta43.c')
        if not original.is_file():
            self.skipTest('Generated source unavailable')
        raw=original.read_text()
        digest=hashlib.sha256(raw.encode()).hexdigest()
        if digest==ctl.stage_d.PINNED_SOURCE_SHA:
            stage_d=ctl.stage_d.patch(raw)
            actual_stage_g=ctl.patch(raw)
        elif digest==ctl.PINNED_STAGE_G_SHA:
            actual_stage_g=raw
            stage_d=ctl.inherited_validator_shadow(raw)
        else:
            self.skipTest('Unknown generated source; production builder independently rejects it')
        self.assertEqual(ctl.inherited_validator_shadow(actual_stage_g),stage_d)
        self.assertIn(ctl.DISPATCH_NEW, actual_stage_g)
        self.assertIn(ctl.DISPATCH_OLD, stage_d)
        seen=[]
        def original_validator(app, src):
            seen.append((app,src))
            return 23
        self.assertEqual(ctl.validate_compiled_with_inherited(b'fake linked app',actual_stage_g,original_validator),23)
        self.assertEqual(seen,[(b'fake linked app',stage_d)])
        # The real service source must not be passed to the old validator.
        self.assertNotIn(ctl.GAP_INCLUDE,seen[0][1])

    def test_legacy_validation_fails_closed_on_any_other_change(self):
        original=(ROOT/'hardware/ac791n/build/beta43_src/bboy_beta43.c')
        if not original.is_file():
            self.skipTest('Generated source unavailable')
        raw=original.read_text()
        digest=hashlib.sha256(raw.encode()).hexdigest()
        if digest==ctl.stage_d.PINNED_SOURCE_SHA:s=ctl.patch(raw)
        elif digest==ctl.PINNED_STAGE_G_SHA:s=raw
        else:self.skipTest('Unknown generated source; production builder independently rejects it')
        rejected=[s.replace(ctl.GUARD,'#define FL_RANGE_OK(off, n) 1u'),
                  s.replace(ctl.DISPATCH_NEW,ctl.DISPATCH_OLD),
                  s.replace(ctl.GAP_DECL,ctl.GAP_DECL.replace('bb71g_gap_service','bb71g_wrong_service')),
                  s.replace(ctl.GAP_INCLUDE,'')]
        for changed in rejected:
            with self.subTest(sha=hashlib.sha256(changed.encode()).hexdigest()[:12]):
                with self.assertRaisesRegex(ValueError,'STOP'):
                    ctl.validate_compiled_with_inherited(b'anything',changed,lambda app,src:None)

    def test_builder_preserves_inherited_validator_and_restores_it(self):
        s=(TOOLS/'build_beta71_stage_g.py').read_text()
        self.assertIn('inherited_validator=b699.validate_linked',s)
        self.assertIn('gate.validate_compiled_with_inherited(app,real_source,inherited_validator)',s)
        self.assertIn('b699.validate_linked=inherited_validator',s)
        self.assertIn('b699.main()',s)

    def test_wrong_source_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'STOP'):
            ctl.patch('impossible unknown source')

    def test_read_only_gap_geometry(self):
        c=(ROOT/'hardware/ac791n/project/bb71g_gap_read.c').read_text()
        for expected in ['#define BB71G_BASE 0x00093000u','#define BB71G_END  0x00097000u',
                         '#define BB71G_PAGES 64u','#define BB71G_READ_BYTES 32u',
                         'ota_fread(off,buf,BB71G_READ_BYTES)','bb40_audio_idle()',
                         'page>=BB71G_PAGES','p[9]>=BB71G_CHUNKS_PER_PAGE','ota_frame_done();']:
            self.assertIn(expected,c)
        for forbid in ['fl_erase(', 'fl_write(', 'fl_prog(', 'ota_erase(', 'ota_prog(', 'flash_write(', 'flash_erase(', 'ota_fwrite(']:
            self.assertNotIn(forbid,c)
        self.assertEqual(host.COUNT,512)
        self.assertEqual(host.BASE,0x93000)
        self.assertEqual(host.LENGTH,0x4000)

    def test_freestanding_device_service_simulation(self):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:self.skipTest('No C host compiler')
        with tempfile.TemporaryDirectory() as td:
            target=Path(td)/'bb71g_host'
            res=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-O2',
                  '-ffreestanding','-fno-builtin','-I'+str(ROOT/'hardware/ac791n/project'),
                  str(ROOT/'tests/beta71_stage_g_read_host.c'),'-o',str(target)],capture_output=True,text=True)
            self.assertEqual(res.returncode,0,res.stdout+res.stderr)
            run=subprocess.run([str(target)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_host_wire_codec_rejects_truncation_checksum_and_mismatches(self):
        i=511;nonce=1234
        payload=bytes((x*7+9)&255 for x in range(32))
        w=bytearray([0xF0,0x7D,0x42,0x42,0x01,0x45,nonce&127,(nonce>>7)&127,63,0,7,0,1]);
        for b in payload:w.extend((b>>4,b&15))
        w.append((127-sum(w[1:])%128)%128);w.append(0xF7)
        self.assertEqual(len(w),79)
        self.assertEqual(host.decode(w,i,nonce),payload)
        self.assertEqual(host.request(i,nonce),(0x7D,0x42,0x42,1,5,nonce&127,(nonce>>7)&127,63,0,7))
        corrupted=bytearray(w);corrupted[20]^=1
        with self.assertRaisesRegex(ValueError,'checksum'):host.decode(corrupted,i,nonce)
        with self.assertRaisesRegex(ValueError,'truncated'):host.decode(w[:-1],i,nonce)
        with self.assertRaisesRegex(ValueError,'nonce/page/chunk'):host.decode(w,i,nonce+1)
        status=bytearray(w);status[11]=2;status[77]=(127-sum(status[1:77])%128)%128
        with self.assertRaisesRegex(ValueError,'device read rejected'):host.decode(status,i,nonce)

    def test_review_builder_does_not_flash_and_pins_good_reference(self):
        b=(TOOLS/'build_beta71_stage_g.py').read_text()
        self.assertIn('REFERENCE_999_SHA',b)
        self.assertIn('reference998',b)
        self.assertIn('reference999',b)
        self.assertIn('STAGE G',b)
        self.assertNotIn('ota_write(',b)
        self.assertNotIn('    fl_erase(',b)
        self.assertNotIn('flash_device(',b)

if __name__=='__main__':unittest.main()
