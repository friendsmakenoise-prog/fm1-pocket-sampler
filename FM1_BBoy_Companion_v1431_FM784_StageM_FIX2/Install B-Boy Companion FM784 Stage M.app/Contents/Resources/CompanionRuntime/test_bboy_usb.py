"""Read-only USB MIDI identity SysEx encoding / response / negative test."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bboy_usb as u


def reply(identity='FM-1_990'):
    body=identity.encode('ascii').ljust(27,b'\0')
    raw=bytes([0,0x59,0x11,27,0,0])+body+bytes([(~sum(body))&255])
    return u.pack7(raw)

class UsbTests(unittest.TestCase):
    def test_ota_v15_identity_request_exact(self):
        self.assertEqual(u.unpack7(bytes(u.identity_sysex_data())), bytes([0,0x59,0x11,0,0,0,255]))
        # No soft-upgrade request F0 22 24 35 7F F7, no 0x30 OTA read.
        self.assertNotEqual(bytes(u.identity_sysex_data()),bytes([0x22,0x24,0x35,0x7f]))
    def test_pack7_roundtrip_all_7bit_framing(self):
        for n in range(1,50):
            raw=bytes((i*63+143)&255 for i in range(n))
            packed=u.pack7(raw)
            self.assertTrue(all(x<128 for x in packed))
            self.assertEqual(u.unpack7(packed),raw)
    def test_expected_reply(self):
        self.assertEqual(u.parse_identity_reply(reply()),'FM-1_990')
    def test_reply_other_version(self):
        self.assertEqual(u.parse_identity_reply(reply('FM-1_991')),'FM-1_991')
    def test_reject_corrupted_checksum(self):
        bits=bytearray(u.unpack7(reply()))
        bits[8]^=12
        self.assertIsNone(u.parse_identity_reply(u.pack7(bits)))
    def test_reject_nonmatching_update_opcode(self):
        bits=bytearray(u.unpack7(reply()));bits[2]=0x30
        self.assertIsNone(u.parse_identity_reply(u.pack7(bits)))
    def test_wrong_vendor(self):
        self.assertIsNone(u.parse_identity_reply(reply('OTHER_990')))
    def test_reject_malformed_or_bad_midi(self):
        for bad in (b'',b'\xff',b'\x00\x01\x02',b'\x00'*100):
            self.assertIsNone(u.parse_identity_reply(bad))
    def test_suggest_only_unique_pair(self):
        p=u.MidiPorts(('EVO4','Felucca'),('Felucca','EVO4'))
        self.assertEqual(u.likely_pair(p),('Felucca','Felucca'))
        p2=u.MidiPorts(('Felucca a','Felucca b'),('Felucca',))
        self.assertIsNone(u.likely_pair(p2))
    def test_probe_sends_one_identity_request_only(self):
        sent=[]
        class Port:
            def __init__(self,kind):self.kind=kind;self.calls=0
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def iter_pending(self):
                self.calls+=1
                if self.calls==1:return []
                return [SimpleNamespace(type='sysex',data=tuple(reply()))]
            def send(self,msg):sent.append(msg)
        midi_in=Port('in');midi_out=Port('out')
        fake=SimpleNamespace(
            open_input=lambda name:midi_in,
            open_output=lambda name:midi_out,
            Message=lambda typ,data:SimpleNamespace(type=typ,data=data))
        with patch.object(u,'_mido',return_value=fake):
            identity=u.probe_identity('Felucca','Felucca',timeout=.4)
        self.assertEqual(identity,'FM-1_990')
        self.assertEqual(len(sent),1)
        self.assertEqual(sent[0].type,'sysex')
        self.assertEqual(bytes(sent[0].data),bytes(u.identity_sysex_data()))

    def test_bad_ports_timeout_fails_without_io(self):
        for args in [('', 'Felucca'),('Felucca','')]:
            with self.assertRaises(ValueError):u.probe_identity(*args)
        with self.assertRaises(ValueError):u.probe_identity('F','F',timeout=100)

if __name__=='__main__':unittest.main()
