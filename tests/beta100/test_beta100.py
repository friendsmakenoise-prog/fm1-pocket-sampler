"""Host-only regression tests. Run on Mac without USB or FW updater."""
from __future__ import annotations
import hashlib,importlib.util,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
PROJECT=ROOT/'hardware/ac791n/project'
COMP=ROOT/'companion'
SCRIPT=ROOT/'scripts'
sys.path.insert(0,str(COMP));sys.path.insert(0,str(SCRIPT))
import beta100_sample_swap as swap

class Beta100(unittest.TestCase):
    def test_native_slot_classifier(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'native'
            subprocess.run(['cc','-std=c11','-Os','-Wall','-Wextra','-Werror',
                '-I',str(PROJECT),'-I',str(ROOT/'tests/beta100'),
                str(ROOT/'tests/beta100/policy_native.c'),'-o',str(target)],check=True)
            r=subprocess.run([str(target)],capture_output=True,text=True,check=True)
            self.assertIn('PASS Beta 1.0.0',r.stdout)
    def test_preview_ulaw_real_length(self):
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/'A.ulaw';file.write_bytes(b'\xff'*76800)
            r=swap.preview('A',file)
            self.assertEqual(r['prepared_bytes'],76800)
            self.assertTrue(r['hardware_unchanged'])
            self.assertEqual(r['target_firmware'],'FM-1_811')
            file.write_bytes(b'\x00'*100)
            with self.assertRaises(swap.Stop):swap.preview('A',file)
    def test_confirmation_before_any_port_access(self):
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/'A.ulaw';file.write_bytes(b'\xff'*76800)
            with patch.object(swap,'modules',side_effect=AssertionError('opened USB')):
                with self.assertRaises(swap.Stop):
                    swap.send('A',file,'Felucca','replace-anyway','no confirmation')
    def test_wrong_firmware_identity_refuses_before_destructive_action(self):
        class Ports:inputs=('Felucca',);outputs=('Felucca',)
        class USB:
            def list_ports(self):return Ports()
            def probe_identity(self,*a,**kw):return 'FM-1_808'
            def _mido(self):raise AssertionError('should not create MIDI')
        class W:
            PFX=b'\x7d\x42\x42\x03';COUNT=2400;BYTES=76800
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'C.ulaw';f.write_bytes(b'\xff'*76800)
            with patch.object(swap,'modules',return_value=(W(),USB())):
                with self.assertRaisesRegex(swap.Stop,'FM-1_811'):
                    swap.send('C',f,'Felucca','replace-anyway','REPLACE ANYWAY C')
    def test_new_opcode_distinct_and_correct_checksum(self):
        class W:
            BEGIN=0x21
            def packet(self,op,slot,nonce,payload):
                self_check=(op==0x21 and slot=='B' and len(payload)==4)
                if not self_check:raise AssertionError('bad baseline')
                data=bytearray(b'\x7d\x42\x42\x03'+bytes([op,nonce&127,nonce>>7,1,0,0,4]))
                for v in payload:data.extend((v>>4,v&15))
                data.append((127-(sum(data)&127))&127)
                return bytes(data)
        for mode,opcode in [('backup-replace',0x29),('replace-anyway',0x2a)]:
            frame=swap.custom_begin(W(),'B',1234,b'\x11'*76800,mode)
            self.assertEqual(len(frame),20)
            self.assertEqual(frame[4],opcode)
            self.assertEqual(sum(frame)&127,127)
            self.assertTrue(all(x<128 for x in frame))
    def test_source_transform_only_one_include_and_valid_parent(self):
        import beta100_firmware_link as link
        example=('#include "stagebi_provisioner_service.c"\n'
           'if (!bk11j_usb_service() && !stagebi_usb_service() && !bbx_receipt_service()) {}\n'
           'bk11k_boot_mount();\n')
        with patch.object(link,'PARENT_SHA',hashlib.sha256(example.encode()).hexdigest()):
            output=link.transform(example)
            self.assertIn('beta100_abc_swap_service.c',output)
            self.assertIn('#define stagebi_usb_service beta100_legacy_blank_service',output)
            self.assertEqual(output.count('stagebi_usb_service() && !bbx_receipt_service()'),1)
        with self.assertRaises(RuntimeError):link.transform(example+'tampered')
    def test_canonical_bk11k_source_generator_and_exact_sha_gate(self):
        import beta100_firmware_link as link
        import types
        example=('#include "stagebi_provisioner_service.c"\n'
                 'if (!bk11j_usb_service() && !stagebi_usb_service() && !bbx_receipt_service()) {}\n'
                 'bk11k_boot_mount(); /* D9000: read only, verify entire image before use */\n')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            path=(root/'hardware/ac791n/build/stagebk11k_physical_link/'
                  'BK11K_FM808_PHYSICAL_DX7_SOURCE_ONLY.c')
            def canonical_builder(r,link_flag):
                self.assertIs(r,root)
                self.assertIs(link_flag,False)
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(example)
            fake=types.SimpleNamespace(build=canonical_builder)
            with patch.dict(sys.modules,{'stagebk11k_physical_link':fake}):
                with patch.object(link,'PARENT_SHA',hashlib.sha256(example.encode()).hexdigest()):
                    self.assertEqual(link.load_bk11k_parent(root),example)
                    self.assertIn('beta100_abc_swap_service.c',link.transform(example))
                with self.assertRaisesRegex(RuntimeError,'pinned FM808 physical source changed'):
                    link.load_bk11k_parent(root)

    def test_strict_foreign_dismount_and_preserve_existing_namespaces(self):
        s=(PROJECT/'beta100_abc_swap_service.c').read_text()
        self.assertIn('bk9_slot_ready[slot]=0u',s)
        self.assertIn('state==B100_OWNED_VALID',s)
        self.assertIn('state==B100_EMPTY',s)
        self.assertIn('beta100_backed_up_on_wire[slot]',s)
        self.assertNotIn('0xD9000',s)
        self.assertIn('bg_receive(&stagebi_usb_receiver',s)
        self.assertIn('ota_frame_done()',s)
    def test_native_harness_uses_real_stagebf_definitions(self):
        native=(ROOT/'tests/beta100/policy_native.c').read_text()
        self.assertIn('#include "../../hardware/ac791n/project/stagebf_onecopy.h"',native)
        self.assertNotIn('#include "policy_stub.h"',native)
        self.assertIn('load_bk11k_parent(root)',(SCRIPT/'beta100_firmware_link.py').read_text())

    def test_no_flash_package_or_firmware_updater_in_beta100(self):
        s=(SCRIPT/'beta100_firmware_link.py').read_text()
        self.assertNotIn('stageaz_fwsc',s)
        self.assertNotIn('rewrap(',s)
        self.assertNotIn('subprocess.run(["M-UPGRADE"',s)
        self.assertIn('SOURCE / LINK ONLY',s)
    def test_gui_syntax_and_two_asset_sections(self):
        s=(COMP/'beta100_companion.py').read_text()
        compile(s,'beta100_companion.py','exec')
        self.assertIn('Sample A / B / C',s)
        self.assertIn('DX7 Banks',s)
        self.assertIn('threading.Thread',s)
    def test_unsafe_overwrite_not_enabled_by_default(self):
        self.assertEqual(swap.IDENTITY,'FM-1_811')
        self.assertNotIn('FM-1_808',swap.IDENTITY)

if __name__=='__main__':unittest.main()
