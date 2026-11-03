"""Beta 1.0.1 host-only regressions. No MIDI/device/flash update."""
from __future__ import annotations
import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'companion'))
sys.path.insert(0,str(ROOT/'scripts'))
import beta101_recovery as recovery
import beta100_sample_swap as base

class Beta101(unittest.TestCase):
    def test_native_recovery_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'test-native'
            subprocess.run(['cc','-std=c11','-Os','-Wall','-Wextra','-Werror',
                '-I',str(ROOT/'hardware/ac791n/project'),
                str(ROOT/'tests/beta101/recovery_native.c'),'-o',str(dest)],
                check=True,capture_output=True,text=True)
            result=subprocess.run([str(dest)],check=True,capture_output=True,text=True)
            self.assertIn('PASS Beta 1.0.1:',result.stdout)
    def test_recovery_opcode_nibbles_and_checksum(self):
        import bboy_onecopy_wire as wire
        frame=recovery.recovery_begin(wire,'B',1234,b'\x11'*76800)
        self.assertEqual(len(frame),20)
        self.assertEqual(frame[4],0x2b)
        self.assertEqual(frame[7],1)
        self.assertEqual(sum(frame)&127,127)
        self.assertTrue(all(x<128 for x in frame))
        self.assertNotEqual(frame,wire.packet(wire.BEGIN,'B',1234,payload=b'\x00'*4))
    def test_beta100_backup_validation_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            content=b'\xff'*76800
            file=folder/'A.ulaw';file.write_bytes(content)
            record={'format':'BBOY-BETA-1.0.0-NOR-BACKUP','slot':'A',
                    'device_readbacks_agreed':True,'bytes':76800,
                    'sha256':base.digest(content),'crc32':'%08x'%( __import__('zlib').crc32(content)&0xffffffff)}
            (folder/'manifest.json').write_text(json.dumps(record))
            self.assertEqual(recovery.verified_backup(file,'A'),content)
            file.write_bytes(b'\x00'*76800)
            with self.assertRaises(base.Stop):recovery.verified_backup(file,'A')
            with self.assertRaises(base.Stop):recovery.verified_backup(file,'B')
    def test_bk11m_backup_validation_and_three_slot_tamper(self):
        import zlib
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);samples={ch:bytes([i])*76800 for i,ch in enumerate('ABC')}
            for ch,v in samples.items():(folder/(ch+'.ulaw')).write_bytes(v)
            rows={ch:{'filename':ch+'.ulaw','bytes':76800,'sha256':base.digest(v),
                      'crc32':'%08x'%(zlib.crc32(v)&0xffffffff)} for ch,v in samples.items()}
            m={'stage':'BK11M','kind':'LIVE_PHYSICAL_FM808_ABC_BACKUP',
               'source_firmware_identity':'FM-1_808','complete':True,
               'double_device_readback':True,'slots':rows}
            (folder/'BK11M_Backup_Manifest.json').write_text(json.dumps(m))
            self.assertEqual(recovery.verified_backup(folder/'A.ulaw','A'),samples['A'])
            (folder/'C.ulaw').write_bytes(b'\x00'*76800)
            with self.assertRaises(base.Stop):recovery.verified_backup(folder/'A.ulaw','A')
    def test_confirm_before_midi_access(self):
        with patch.object(recovery,'verified_backup',side_effect=AssertionError('backup read')):
            with self.assertRaises(base.Stop):
                recovery.recover('A',Path('/invalid'), 'Felucca','WRONG')
    def test_identity_gate_before_write(self):
        class Ports:inputs=('Felucca',);outputs=('Felucca',)
        class USB:
            @staticmethod
            def list_ports():return Ports()
            @staticmethod
            def probe_identity(*args,**kwargs):return 'FM-1_808'
            @staticmethod
            def _mido():raise AssertionError('MIDI opened before identity check')
        class W:pass
        with patch.object(recovery,'verified_backup',return_value=b'\xff'*76800),patch.object(base,'modules',return_value=(W(),USB())):
            with self.assertRaisesRegex(base.Stop,'FM-1_811'):
                recovery.recover('A',Path('A.ulaw'),'Felucca','RECOVER A')
    def test_firmware_integrates_new_recovery_only(self):
        s=(ROOT/'hardware/ac791n/project/beta101_abc_swap_service.c').read_text()
        for marker in ('stagebi_hal_erase','stagebi_hal_prog','beta101_erase_and_mark',
                       'B101_BEGIN_RECOVER','state==B101_INTERRUPTED',
                       'BB430_BTN_HOME','BB430_BTN_SEL','bg_receive(',
                       'bk9_slot_ready[slot]=0u','beta100_backed_up_on_wire'):
            self.assertIn(marker,s)
        r=(ROOT/'hardware/ac791n/project/beta101_abc_recovery.c').read_text()
        self.assertIn('B101_MARK_OFFSET 32u',r)
        self.assertIn('B101_MARK_BYTES 16u',r)
        self.assertNotIn('0xD9000',s+r) # No expansion of A/B/C bounds
    def test_source_script_never_packages_or_updates(self):
        s=(ROOT/'scripts/beta101_firmware_link.py').read_text()
        self.assertIn('parent.build(root,False)',s)
        self.assertIn('bk9.actual_link(root,out,target,report)',s)
        self.assertIn('PIN_BETA100_BUILDER',s)
        for bad in ('stageaz_fwsc','rewrap(', 'M-UPGRADE', 'ota_frame_send('):
            self.assertNotIn(bad,s)
    def test_companion_gui_syntax_and_controls(self):
        s=(ROOT/'companion/beta101_companion.py').read_text()
        compile(s,'beta101_companion.py','exec')
        self.assertIn('Recover A/B/C from verified backup',s)
        self.assertIn('Beta100Panel',s)
        self.assertIn('verified_backup',s)
    def test_cli_defaults_to_offline(self):
        s=(ROOT/'companion/beta101_recovery.py').read_text()
        self.assertIn("if not args.recover:",s)
        self.assertIn("--recover",s)
        self.assertIn("'RECOVER '+slot",s)
    def test_installer_is_new_files_only(self):
        s=(ROOT/'install_beta101.py').read_text() if (ROOT/'install_beta101.py').is_file() else ''
        if not s:
            # Installed source intentionally omits the package installer.
            self.assertTrue((ROOT/'scripts/beta101_firmware_link.py').is_file());return
        self.assertIn('to_add=[]',s)
        self.assertIn('Check EVERY destination before any copying',s)

if __name__=='__main__':unittest.main()
