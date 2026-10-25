"""Offline assertions only. No USB, MIDI, device, firmware build, erase or programming."""
import importlib.util
import os,sys,unittest,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def load(path,name):
    p=ROOT/path
    spec=importlib.util.spec_from_file_location(name,p)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod
ctl=load('hardware/ac791n/tools/beta895_fullflash_readonly_controls.py','m95controls')
host=load('scripts/fm1-stageM-double-read.py','m95host')

class ReadProtocolTests(unittest.TestCase):
    def reply(self,idx,nonce,status=0,flashok=1):
        page,chunk=divmod(idx,8)
        data=bytes((i*17+idx)&255 for i in range(32))
        wire=[240,125,66,66,1,70,nonce&127,(nonce>>7)&127,page&127,(page>>7)&127,chunk,status,flashok]
        for x in data:wire.extend((x>>4,x&15))
        wire.append((127-sum(wire[1:])%128)%128)
        wire.append(247)
        return bytes(wire),data
    def test_exact_1mib_address_range(self):
        self.assertEqual(host.COUNT,32768)
        self.assertEqual(host.frame_request(0,0), (125,66,66,1,6,0,0,0,0,0))
        self.assertEqual(host.frame_request(32767,16383), (125,66,66,1,6,127,127,127,31,7))
        for bad in (-1,32768):
            with self.assertRaises(ValueError):host.frame_request(bad,0)
    def test_identity_and_crc(self):
        for idx in (0,7,8,512,4095,32767):
            msg,raw=self.reply(idx,11005)
            self.assertEqual(host.frame_decode(msg,idx,11005),raw)
    def test_stale_frame_refused(self):
        msg,_=self.reply(1390,2345)
        for bad_idx,bad_nonce in ((1391,2345),(1390,2346)):
            with self.assertRaises(host.ReadFailure):host.frame_decode(msg,bad_idx,bad_nonce)
    def test_bad_checksum_refused(self):
        msg,_=self.reply(20,1)
        damaged=bytearray(msg);damaged[13]^=1
        with self.assertRaises(host.ReadFailure):host.frame_decode(damaged,20,1)
    def test_status_never_returns_data(self):
        for st,ok in ((2,1),(3,1),(0,0)):
            msg,_=self.reply(10,500,status=st,flashok=ok)
            with self.assertRaises(host.ReadFailure):host.frame_decode(msg,10,500)
    def test_bad_nibbles_and_header(self):
        msg,_=self.reply(100,17)
        bad=bytearray(msg);bad[14]=0x20
        bad[77]=(127-sum(bad[1:77])%128)%128
        with self.assertRaises(host.ReadFailure):host.frame_decode(bad,100,17)
        with self.assertRaises(host.ReadFailure):host.frame_decode(msg[:50],100,17)
    def test_exact_port_name(self):
        with self.assertRaises(host.ReadFailure):host.choose(['FM1 MIDI OUT'],'FM1','output')
        self.assertEqual(host.choose(['FM1 MIDI OUT'],'FM1 MIDI OUT','output'),'FM1 MIDI OUT')
    def test_refuse_short_backup(self):
        with self.assertRaises(host.ReadFailure):host.save_verified(b'x',Path('/tmp/unused-fm1-stageM'))

class SourceSafetyTests(unittest.TestCase):
    def setUp(self):
        self.service=(HERE/'fixtures/beta895_FM783_stageG.c').read_text()
    def test_baseline_service_pinned(self):
        self.assertEqual(ctl.sha(self.service), 'ee813efd7f42842eadc554d52c43b9f9608d7aac758c906c56bdee3cfe88e662')
    def test_fullflash_modification_reversible(self):
        edited=ctl.patch_service(self.service,ctl.sha(self.service))
        self.assertEqual(ctl.sha(edited),ctl.DIAG_SERVICE_SHA)
        self.assertEqual(ctl.unpatch_service(edited,ctl.sha(self.service)),self.service)
        self.assertIn('p[4]!=0x06u',edited)
        self.assertEqual(edited.count('BBOY GAP READONLY 71 STAGE G'),1)
        self.assertEqual(edited.count('BBOY FULL FLASH READ ONLY 895'),1)
        self.assertIn('wire[5]=0x46u',edited)
        self.assertIn('!recovery_mode',edited)
        self.assertIn('0x00100000u',edited)
        self.assertIn('ota_fread',edited)
        self.assertNotIn('fl_prog',edited)
        self.assertNotIn('fl_erase',edited)
    def test_service_modification_does_not_accept_unknown_input(self):
        with self.assertRaises(ValueError):ctl.patch_service(self.service+'\n//noise\n',ctl.sha(self.service))
    def test_unmodified_ota_write_gate(self):
        # Synthetic isolated source, the actual 2MB main C is validated by pinned SHA in builder.
        mock='\n'.join([ctl.WRITE_GATE]*3)+ '\n'+ctl.MAIN_OLD+'\n'
        save_sha=ctl.MAIN_BASE_SHA
        try:
            ctl.MAIN_BASE_SHA=ctl.sha(mock)
            result=ctl.patch_main(mock,ctl.MAIN_BASE_SHA)
            self.assertEqual(result.count(ctl.WRITE_GATE),3)
            self.assertEqual(ctl.unpatch_main(result),mock)
            self.assertNotIn(ctl.MAIN_OLD,result)
        finally:ctl.MAIN_BASE_SHA=save_sha
    def test_main_source_refuses_write_gate_change(self):
        fake=ctl.MAIN_OLD+'\n' + ctl.WRITE_GATE
        with self.assertRaises(ValueError):ctl.patch_main(fake,ctl.sha(fake))

    def test_precompile_stage86_service_hook_and_reverse(self):
        # The inherited builder calls gaptrim.patch_gap() before compiling.
        # Exercise precisely that ordering rather than editing an existing C
        # file too early from SEED["build_app"].
        calls=[0]
        original=self.service
        def legacy_patch(src):
            self.assertEqual(src,'pinned-stageG-source')
            return original
        def legacy_shadow(src):
            self.assertEqual(src,original)
            return 'pinned-stageG-source'
        patch,shadow=ctl.make_service_transform(legacy_patch,legacy_shadow,calls)
        compiled_source=patch('pinned-stageG-source')
        self.assertEqual(calls,[1])
        self.assertEqual(ctl.sha(compiled_source),ctl.DIAG_SERVICE_SHA)
        self.assertEqual(shadow(compiled_source),'pinned-stageG-source')
        self.assertEqual(compiled_source.count('BBOY GAP READONLY 71 STAGE G'),1)
        with self.assertRaises(ValueError):patch('pinned-stageG-source')
        with self.assertRaises(ValueError):shadow(original)

    def test_inherited_stage86_needs_original_marker(self):
        new=ctl.patch_service(self.service,ctl.ORIGINAL_SERVICE_SHA)
        self.assertEqual(new.count('BBOY GAP READONLY 71 STAGE G'),1)
        self.assertEqual(new.count('BBOY FULL FLASH READ ONLY 895'),1)
        # The Stage86 post-link validation still requires the old marker,
        # while the StageM post-link validation requires the new one as well.

    def test_main_fixture_exact_781_783_784_and_reverse(self):
        import zlib
        tool_dir=ROOT/'hardware/ac791n/tools'
        ctrlfile=tool_dir/'beta891_home_save_controls.py'
        fixture=HERE/'fixtures/beta891_fm781_main.c.zlib'
        if not ctrlfile.is_file() or not fixture.is_file():
            self.skipTest('pinned Stage 891 source fixture not installed')
        legacy=load('hardware/ac791n/tools/beta891_home_save_controls.py','m95home')
        source781=zlib.decompress(fixture.read_bytes()).decode()
        source783=legacy.patch(source781)
        source784=ctl.patch_main(source783)
        self.assertEqual(ctl.sha(source784),'a25ad8f5f3fb9ae559e233949a96ccb080c83956f13e210337693d7f46444a59')
        self.assertEqual(ctl.unpatch_main(source784),source783)
        self.assertEqual(legacy.shadow(source783),source781)
        self.assertEqual(source784.count(ctl.WRITE_GATE),3)

    def test_precompile_builder_hook_is_what_is_installed(self):
        builder=(ROOT/'hardware/ac791n/tools/build_beta895_readonly_diagnostic.py').read_text()
        self.assertIn('gap_builder.gaptrim.patch_gap=diagnostic_gap_patch',builder)
        self.assertIn('gap_builder.gaptrim.shadow_gap=diagnostic_gap_shadow',builder)
        self.assertIn('gap_builder.gaptrim.patch_gap=original_gap_patch',builder)
        self.assertNotIn('def build_with_diag()',builder)
    def test_no_writer_in_diagnostic_files(self):
        edit=ctl.patch_service(self.service,ctl.sha(self.service))
        for line in edit.splitlines():
            if line.strip().startswith(('static int ota_erase','static int ota_prog')):self.fail('write callback unexpectedly linked')
        self.assertIn('BBOY FULL FLASH READ ONLY 895',edit)

if __name__=='__main__':unittest.main()
