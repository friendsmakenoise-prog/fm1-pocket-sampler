"""Offline tests of bounded, non-destructive caps protocol."""
import unittest,sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bboy_caps as c
import bboy_usb as usb


def wire_u32(n):return bytes((n>>(7*i))&0x7f for i in range(5))
def response(nonce,good=True):
    msg=bytearray(c.PREFIX+bytes([0x41,nonce&0x7f,(nonce>>7)&0x7f,1,1,3,0]))
    for n in (0x100000,230400,0x97000,0xED000,0):msg.extend(wire_u32(n))
    msg.append((0x7f-(sum(msg)&0x7f))&0x7f)
    if not good:msg[-1]^=1
    return bytes(msg)

class UsbCapsTests(unittest.TestCase):
    def test_request_exact_7bit_namespace(self):
        self.assertEqual(c.request_bytes(0x173),bytes([0x7d,0x42,0x42,1,1,0x73,2]))
        self.assertNotEqual(c.request_bytes(4),bytes(usb.identity_sysex_data()))
    def test_parse_report(self):
        result=c.parse_caps_reply(response(220),220)
        self.assertIsNotNone(result)
        self.assertEqual(result.embedded_audio_seconds,16.0)
        self.assertEqual(result.embedded_rom_sample_bytes,230400)
        self.assertFalse(result.write_enabled)
        self.assertEqual(result.verified_writable_sample_bytes,0)
    def test_malformed_nonce_crc_and_geometry_rejected(self):
        packet=response(9)
        self.assertIsNone(c.parse_caps_reply(packet,10))
        self.assertIsNone(c.parse_caps_reply(response(9,False),9))
        self.assertIsNone(c.parse_caps_reply(packet[:30],9))
        altered=bytearray(packet);altered[31]=10
        altered[-1]=(127-(sum(altered[:-1])&127))&127
        self.assertIsNone(c.parse_caps_reply(bytes(altered),9))
    def test_limited_reply_sends_one_command(self):
        sent=[];nonce=71
        class FakePort:
            def __init__(self,echo):self.echo=echo;self.calls=0
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def iter_pending(self):
                self.calls+=1
                return [] if self.calls==1 else [SimpleNamespace(type='sysex',data=response(nonce))]
            def send(self,msg):sent.append(msg)
        f=FakePort(1)
        m=SimpleNamespace(open_input=lambda name:f,open_output=lambda name:f,
                          Message=lambda typ,data:SimpleNamespace(type=typ,data=data))
        with patch.object(c.secrets,'randbelow',return_value=nonce),patch.object(usb,'_mido',return_value=m):
            got=c.probe_capabilities('Felucca','Felucca',0.3)
        self.assertEqual(got.declared_flash_bytes,1048576)
        self.assertEqual(len(sent),1)
        self.assertEqual(bytes(sent[0].data),c.request_bytes(nonce))
    def test_bad_device_does_not_send(self):
        with self.assertRaises(ValueError):c.probe_capabilities('','Felucca')
    def test_invalid_7bit(self):
        for val in (-1,16384):
            with self.assertRaises(ValueError):c.request_bytes(val)

if __name__=='__main__':unittest.main()
