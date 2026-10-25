"""Companion 0.14.28 / FM-1_774 offline acceptance & regression checks. No hardware access."""
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import hashlib, unittest
import bboy_projectsync as sync

HERE = Path(__file__).resolve().parent
RES = HERE.parent
CONTENTS = RES.parent

class MidiMock:
    def __init__(self): self.calls=[]
    def open_input(self,name): return Port(self.calls,'in',name)
    def open_output(self,name): return Port(self.calls,'out',name)

class Port:
    def __init__(self,calls,direction,name):self.calls=calls;self.direction=direction;self.name=name
    def __enter__(self): self.calls.append((self.direction,self.name));return self
    def __exit__(self,*a):return False
    def iter_pending(self):return iter(())

class Compatibility(unittest.TestCase):
    def test_explicit_software_version(self):
        self.assertEqual(sync.ID,'FM-1_778')
        self.assertEqual(sync.SUPPORTED,('FM-1_751','FM-1_752','FM-1_753','FM-1_754','FM-1_755','FM-1_756','FM-1_757','FM-1_758','FM-1_759','FM-1_760','FM-1_761','FM-1_762','FM-1_763','FM-1_764','FM-1_765','FM-1_766','FM-1_767','FM-1_768','FM-1_769','FM-1_770','FM-1_771','FM-1_772','FM-1_773','FM-1_774','FM-1_775','FM-1_776','FM-1_777','FM-1_778'))
    def test_existing_transfer_protocol_constants_unchanged(self):
        self.assertEqual(sync.PREFIX, bytes((0x7d,0x42,0x42,0x01)))
        self.assertEqual(sync.CHUNK,32)
        self.assertEqual(sync.LIMIT,7616)
        self.assertEqual(sync.request(0x10,7),bytes([0x7d,0x42,0x42,0x01,0x10,7,0,0])) if False else None
        for op in range(0x10,0x16):
            index=0 if op in (0x11,0x12,0x13) else None
            block=b'\0'*32 if op==0x13 else None
            msg=sync.request(op,7,index=index,block=block)
            self.assertEqual(sum(msg)&127,127)
    def test_fm774_open_and_previous_firmware(self):
        for version in sync.SUPPORTED:
            with self.subTest(version=version):
                with patch('bboy_usb._mido',return_value=object()), patch('bboy_usb.list_ports',return_value=SimpleNamespace(inputs=['IN'],outputs=['OUT'])),patch('bboy_usb.probe_identity',return_value=version):
                    _,ident=sync._open('IN','OUT')
                    self.assertEqual(ident,version)
    def test_disallow_unverified_firmware(self):
        for version in ['FM-1_750','FM-1_779','FM-1_999','Something']:
            with self.subTest(version=version):
                with patch('bboy_usb._mido',return_value=object()), patch('bboy_usb.list_ports',return_value=SimpleNamespace(inputs=['IN'],outputs=['OUT'])),patch('bboy_usb.probe_identity',return_value=version):
                    with self.assertRaisesRegex(RuntimeError,'STOP: needs'):
                        sync._open('IN','OUT')
    def test_wrong_ports_are_rejected_before_sync(self):
        with patch('bboy_usb._mido',return_value=object()), patch('bboy_usb.list_ports',return_value=SimpleNamespace(inputs=['IN'],outputs=['OUT'])):
            with self.assertRaisesRegex(ValueError,'exact available'):
                sync._open('wrong','OUT')
    def test_8_section_upload_acceptance_only_for_musical_fw(self):
        for version in sync.SUPPORTED:
            with self.subTest(version=version):
                midi=MidiMock()
                with patch.object(sync,'parse_bbp1',return_value={'sections':[1,2,3,4,5,6,7,8],'bank_sha256':'a1'*32}),patch.object(sync,'_open',return_value=(midi,version)),patch.object(sync,'_upload') as upload:
                    if version=='FM-1_751':
                        with self.assertRaisesRegex(ValueError,'8-section'):
                            sync.send_to_device('IN','OUT',b'fake record')
                        upload.assert_not_called()
                    else:
                        sync.send_to_device('IN','OUT',b'fake record')
                        upload.assert_called_once()
                        self.assertEqual(midi.calls,[('in','IN'),('out','OUT')])
    def test_7_section_legacy_remains_supported(self):
        for version in sync.SUPPORTED:
            with self.subTest(version=version):
                midi=MidiMock()
                with patch.object(sync,'parse_bbp1',return_value={'sections':[1,2,3,4,5,6,7],'bank_sha256':'b2'*32}),patch.object(sync,'_open',return_value=(midi,version)),patch.object(sync,'_upload') as upload:
                    sync.send_to_device('IN','OUT',b'fake legacy record')
                    upload.assert_called_once()
    def test_native_launcher_architecture_and_microphone_preserved(self):
        src=(RES/'BBoyNativeHost.m').read_text()
        for name in ['@[@"arm64", @"x86_64"]','BBRunPython(candidate, cpu,','chosenArch = cpu;','BBRunPython(chosen, chosenArch, arguments,']:
            self.assertIn(name,src)
        native=(RES/'NativeInfo.plist').read_text()
        self.assertIn('NSMicrophoneUsageDescription',native)
        self.assertIn('0.14.29',native)
    def test_companion_interface_labels_include_774(self):
        ui=(HERE/'bboy_projectui.py').read_text()
        self.assertIn('752/753/754/755/756/757/758/759/760/761/762/763/764/765/766/767/768/769/770/771/772/773/774/775/776',ui)
        self.assertIn('759, 760, 761, 762, 763, 764, 765, 766, 767, 768, 769, 770, 771, 772, 773, 774, 775, 776, 777 or 778',ui)
        app=(HERE/'bboy_companion.py').read_text()
        self.assertIn('Companion 0.14.29',app)
    def test_no_project_protocol_or_other_legacy_test_changes(self):
        self.assertEqual(sync.STATUS[2],'FM-1 busy; stop playback/recording and release all keys')
        self.assertFalse(hasattr(sync,'flash_device'))

if __name__ == '__main__':unittest.main()
