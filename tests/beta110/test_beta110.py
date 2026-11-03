"""Beta 1.1.0: USB/Companion safety and integrated FM811 review-contract tests."""
from __future__ import annotations
import ast
import hashlib
import importlib.util
import json
import pathlib
import struct
import sys
import tempfile
import types
import unittest
import unittest.mock
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMPANION = ROOT/'companion'
SCRIPTS = ROOT/'scripts'
if str(COMPANION) not in sys.path:sys.path.insert(0,str(COMPANION))
if str(SCRIPTS) not in sys.path:sys.path.insert(0,str(SCRIPTS))
import beta110_dx7_swap as client


class FakeWire:
    BankError = ValueError
    SIZE = 8192
    CHUNKS = 256
    CHUNK = 32
    PFX = b'\x7d\x42\x42\x04'
    CAPS,BEGIN,DATA,VERIFY,ABORT,READ_BEGIN,READ,READ_END=range(0x30,0x38)
    OK,ACCEPT,VERIFIED,LOCKED,BUSY,INVALID,SESSION,ORDER,CRC,IO,MISSING=range(11)
    @staticmethod
    def read_bank(path):
        raw = pathlib.Path(path).read_bytes()
        FakeWire.inspect_bank(raw)
        return raw
    @staticmethod
    def inspect_bank(raw):
        if len(raw)!=8192 or raw[:4]!=b'TEST':
            raise ValueError('fake invalid BK11 image')
        return {'image_sha256':hashlib.sha256(raw).hexdigest()}
    @staticmethod
    def packet(op,nonce,index=0,payload=b''):
        body=bytearray(FakeWire.PFX+bytes((op,nonce&127,nonce>>7,0,index&127,index>>7,len(payload))))
        for v in payload:body.extend((v>>4,v&15))
        body.append((127-sum(body)%128)&127)
        return bytes(body)
    @staticmethod
    def parse_reply(raw,*,op,nonce,index=0,with_data=False):
        if raw[0]!=240 or raw[-1]!=247 or raw[1:6]!=FakeWire.PFX+b'\x60':
            raise ValueError('bad reply prefix')
        if (sum(raw[1:-1])&127)!=127:raise ValueError('checksum mismatch')
        if raw[6]!=op or raw[7]|raw[8]<<7!=nonce or raw[10]|raw[11]<<7!=index:
            raise ValueError('stale packet')
        if with_data:
            b=raw[13:-2]
            return raw[12],bytes((b[i]<<4)|b[i+1] for i in range(0,64,2))
        return raw[12],b''


def sample(fill):
    return b'TEST'+bytes([fill])*8188

class FakeMessage:
    def __init__(self,kind='sysex',data=b''):
        self.type=kind;self.data=tuple(data)

class FakeDevice:
    """Immediate per-packet native 0x04 host simulation; no real MIDI IO."""
    def __init__(self, existing=None, corrupt_read=False, reject_begin=False):
        self.bank=existing
        self.queue=[]
        self.sent=[]
        self.erased=0
        self.buf=bytearray()
        self.crc=None
        self.corrupt_read=corrupt_read
        self.reject_begin=reject_begin
        self._read_calls=0
        self.read_seq=[]
    def iter_pending(self):
        data=self.queue[:];self.queue.clear()
        return iter(data)
    def send(self,msg):
        body=bytes(msg.data)
        self.sent.append(body)
        if body[:4]!=FakeWire.PFX or (sum(body)&127)!=127:
            raise AssertionError('client sent malformed 0x04 frame')
        op,low,hi,slot,idxlow,idxhi,count=body[4:11]
        nonce=low|hi<<7;index=idxlow|idxhi<<7
        data=bytes((body[11+i*2]<<4)|body[12+i*2] for i in range(count))
        status=FakeWire.ACCEPT
        out=b''
        if op==FakeWire.CAPS:status=FakeWire.OK
        if op==FakeWire.READ_BEGIN:
            if self.bank is None:status=FakeWire.MISSING
            else:self._read_calls+=1
        if op==FakeWire.READ:
            assert self.bank is not None
            out=self.bank[index*32:(index+1)*32]
            if self.corrupt_read and self._read_calls==2 and index==12:out=b'X'*32
            self.read_seq.append(index)
        if op==FakeWire.READ_END:status=FakeWire.VERIFIED
        if op==FakeWire.BEGIN:
            status=FakeWire.LOCKED if self.reject_begin else FakeWire.ACCEPT
            if status==FakeWire.ACCEPT:
                self.erased+=1
                self.crc=int.from_bytes(data,'little')
                self.buf=bytearray()
                self.bank=None
        if op==FakeWire.DATA:
            assert index*32==len(self.buf)
            self.buf+=data
        if op==FakeWire.VERIFY:
            if zlib.crc32(self.buf)&0xffffffff!=self.crc:status=FakeWire.CRC
            else:self.bank=bytes(self.buf);status=FakeWire.VERIFIED
        raw=bytearray(FakeWire.PFX+bytes((0x60,op,low,hi,0,idxlow,idxhi,status)))
        if op==FakeWire.READ and status==FakeWire.ACCEPT:
            for b in out:raw.extend((b>>4,b&15))
        raw.append((127-sum(raw)%128)&127)
        self.queue.append(FakeMessage(data=raw))

class FakePorts:
    inputs=['Felucca'];outputs=['Felucca']

class FakeMidi:
    Message=FakeMessage
    def __init__(self,device):self.device=device
    class _Manager:
        def __init__(self,device):self.device=device
        def __enter__(self):return self.device
        def __exit__(self,*args):return False
    def open_input(self,name):return self._Manager(self.device)
    def open_output(self,name):return self._Manager(self.device)

class Beta110(unittest.TestCase):
    def test_real_dx7_wire_frame_checksums(self):
        import bboy_dx7_wire as wire
        self.assertEqual(wire.PFX, b'\x7d\x42\x42\x04')
        data=bytes(range(32))
        frame=wire.packet(wire.DATA, nonce=773, index=81, payload=data)
        self.assertEqual(len(frame), 76)
        self.assertEqual(sum(frame)&127, 127)
        self.assertEqual(frame[7], 0)
        self.assertEqual(frame[10], 32)

    def test_real_dx7_reply_mido_boundary(self):
        import bboy_dx7_wire as wire
        nonce=773
        header=wire.PFX+bytes((0x60, wire.CAPS, nonce&127, nonce>>7, 0, 0, 0, wire.OK))
        frame=header+bytes(((127-sum(header)%128)&127,))
        status,bytesout=wire.parse_reply(client._reply_body_to_full(frame,wire),
                                         op=wire.CAPS,nonce=nonce)
        self.assertEqual(status,wire.OK)
        self.assertEqual(bytesout,b'')
        bad=bytearray(frame);bad[-1]^=1
        with self.assertRaises(wire.BankError):
            wire.parse_reply(client._reply_body_to_full(bytes(bad),wire),op=wire.CAPS,nonce=nonce)

    def test_pinned_parent_fwsc_wrapper_if_present(self):
        """Exercise the real encrypted 699956 B FM808 wrapper on full local repos."""
        parent=ROOT/'hardware/ac791n/build/stagebk9_factory_free/FM1_BBoy_StageBK9_FM-1_808_FACTORY_FREE_NOR_ONLY_REVIEW_ONLY.fwsc'
        if not parent.is_file():
            self.skipTest('FM808 firmware reference not installed in this minimal host fixture')
        import beta110_fm811_candidate as candidate
        import stageaz_fwsc as fw
        import stagebe_package as be
        pinned=parent.read_bytes()
        logical,parts=fw.parse(pinned,'FM-1_808')
        original=fw.decrypt_flash(parts[0]['raw'])
        existing=original[be.APP:be.APP+339784]
        self.assertEqual(existing.count(b'FM-1_808'),2)
        linked=existing.replace(b'FM-1_808',b'FM-1_994')
        new=candidate.make(ROOT,pinned,linked,fixture=True)
        self.assertEqual(len(new),len(pinned))
        _,repacked=fw.parse(new,'FM-1_811')
        decoded=fw.decrypt_flash(repacked[0]['raw'])
        self.assertEqual(decoded[:0x4000],original[:0x4000])
        self.assertEqual(decoded[be.CFG:],original[be.CFG:])
        self.assertEqual([x['raw'] for x in repacked[1:]],
                         [x['raw'] for x in parts[1:]])
        with self.assertRaises(candidate.Stop):
            candidate.make(ROOT,pinned+b'!',linked,fixture=True)

    def test_parser_mido_boundary(self):
        body=FakeWire.PFX+b'\x60\x30\x03\x00\x00\x00\x00\x00'
        body+=(127-sum(body)%128).to_bytes(1,'little')
        self.assertEqual(client._reply_body_to_full(body,FakeWire),b'\xf0'+body+b'\xf7')
        with self.assertRaises(client.Stop):client._reply_body_to_full(b'bad',FakeWire)
    def test_offline_image_never_touches_midi(self):
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d)/'sample.bin';path.write_bytes(sample(0x32))
            with unittest.mock.patch.object(client,'_wire_and_usb',side_effect=AssertionError('would touch MIDI')):
                # inspect_file only uses bboy_dx7_wire, no USB
                with unittest.mock.patch.dict(sys.modules,{'bboy_dx7_wire':FakeWire}):
                    self.assertEqual(client.inspect_file(path)['image_sha256'],hashlib.sha256(sample(0x32)).hexdigest())
    def _send(self,existing=None,*,identity='FM-1_811',typed='REPLACE DX7 BANK',corrupt=False,reject=False,confirm=None):
        device=FakeDevice(existing,corrupt,reject)
        midi=FakeMidi(device)
        usb=types.SimpleNamespace(list_ports=lambda:FakePorts(),probe_identity=lambda *a,**k:identity,_mido=lambda:midi)
        with tempfile.TemporaryDirectory() as d:
            src=pathlib.Path(d)/'source.bin';src.write_bytes(sample(0x47))
            with unittest.mock.patch.object(client,'_wire_and_usb',return_value=(FakeWire,usb)):
                if confirm is None:confirm=lambda:None
                if not identity=='FM-1_811':
                    with self.assertRaises(client.Stop):client.send(src,'Felucca',typed,confirm=confirm,backup_dir=pathlib.Path(d)/'backups')
                    return device,None
                if typed!='REPLACE DX7 BANK':
                    with self.assertRaises(client.Stop):client.send(src,'Felucca',typed,confirm=confirm,backup_dir=pathlib.Path(d)/'backups')
                    return device,None
                if corrupt or reject:
                    with self.assertRaises(client.Stop):client.send(src,'Felucca',typed,confirm=confirm,backup_dir=pathlib.Path(d)/'backups')
                    return device,None
                out=client.send(src,'Felucca',typed,confirm=confirm,backup_dir=pathlib.Path(d)/'backups')
                if existing is not None:
                    saved=pathlib.Path(out['previous_bank_backup'])
                    self.assertEqual((saved/'dx7_bank.bin').read_bytes(),existing)
                    self.assertTrue(json.loads((saved/'manifest.json').read_text())['two_independent_device_reads_matched'])
                return device,out
    def test_realistic_full_new_bank_transfer(self):
        device,result=self._send()
        self.assertEqual(device.erased,1)
        self.assertEqual(device.bank,sample(0x47))
        self.assertEqual(result['sha256'],hashlib.sha256(sample(0x47)).hexdigest())
        self.assertEqual(device._read_calls,1) # final post-write read
    def test_occupied_bank_backup_precedes_erase(self):
        device,result=self._send(sample(0x11))
        self.assertEqual(device._read_calls,3) # 2 backups + 1 postwrite
        self.assertEqual(device.erased,1)
        begin=next(i for i,body in enumerate(device.sent) if body[4]==FakeWire.BEGIN)
        self.assertEqual(sum(x[4]==FakeWire.READ_END for x in device.sent[:begin]),2)
        self.assertEqual(sum(x[4]==FakeWire.DATA for x in device.sent),256)
    def test_corrupt_existing_read_prevents_erase(self):
        device,result=self._send(sample(0x32),corrupt=True)
        self.assertEqual(device.erased,0)
    def test_begin_locked_prevents_data(self):
        device,result=self._send(reject=True)
        self.assertEqual(device.erased,0)
        self.assertFalse(any(x[4]==FakeWire.DATA for x in device.sent))
    def test_wrong_identity_sends_zero_bytes(self):
        for x in ('FM-1_808','FM-1_810','FM-1_994'):
            device,result=self._send(identity=x)
            self.assertEqual(len(device.sent),0)
    def test_invalid_confirmation_sends_zero_bytes(self):
        device,result=self._send(typed='YES')
        self.assertEqual(len(device.sent),0)
    def test_cancel_confirmation_never_erases(self):
        def cancel():raise client.Stop('cancelled')
        with self.assertRaises(client.Stop):
            self._send(confirm=cancel)
    def test_fragmented_ack_rejected(self):
        with self.assertRaises(client.Stop):client._reply_body_to_full(FakeWire.PFX+b'\x60',FakeWire)
    def test_review_packager_not_uploader(self):
        src=(SCRIPTS/'beta110_fm811_candidate.py').read_text()
        tree=ast.parse(src)
        self.assertIn("NEW = 'FM-1_811'",src)
        self.assertIn('b101.build(root, True)',src)
        self.assertIn('read(root, BASE / PARENT)',src)
        self.assertIn('changed[:0x4000]==plain[:0x4000]',src)
        self.assertNotIn('subprocess.',src)
        self.assertNotIn('mido.',src)
        self.assertFalse(any(isinstance(n,ast.Import) and any(x.name=='subprocess' for x in n.names) for n in ast.walk(tree)))
    def test_companion_preserves_abc_ui(self):
        text=(COMPANION/'beta110_companion.py').read_text()
        ast.parse(text)
        self.assertIn('class Beta110Panel(Beta101Panel)',text)
        self.assertIn('dx7.send(',text)
        self.assertIn('self.send_button',text)
        self.assertIn('self.recover_button',text)
    def test_recovery_source_build_pinned(self):
        script=(SCRIPTS/'beta101_firmware_link.py').read_text()
        self.assertIn('PIN_RECOVERY',script)
        self.assertIn('PIN_NEW_SERVICE',script)
        self.assertIn('parent.build(root,False)',script)

if __name__ == '__main__':unittest.main()
