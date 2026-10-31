#!/usr/bin/env python3
"""Offline Stage BJ regression tests; fake MIDI only, never open hardware."""
from __future__ import annotations
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

SCRIPT=next((p for p in (Path(__file__).resolve().parents[2]/'scripts/stagebk6_fm806_readonly.py', Path(__file__).resolve().parents[1]/'scripts/stagebk6_fm806_readonly.py') if p.is_file()), None)
if SCRIPT is None:raise RuntimeError('Missing Stage BK6 source for test')
spec=importlib.util.spec_from_file_location('stagebk6_under_test',SCRIPT)
bj=importlib.util.module_from_spec(spec)
spec.loader.exec_module(bj)

PFX=b'\x7d\x42\x42\x03'

class StubWire:
    PFX=PFX
    ACK=0x60
    SLOTS='ABC'
    CHUNK=32
    BYTES=76800
    COUNT=2400
    CAPS=0x20
    READ_BEGIN=0x26
    READ=0x27
    READ_END=0x28
    STATUSES={'ok':0,'accepted':1,'verified':2,'locked':3,'busy':4}
    @staticmethod
    def packet(op,slot,nonce,index):
        assert slot=='A'
        return bytes((op,index&127,index>>7,nonce&127,nonce>>7))
    @staticmethod
    def parse_ack(data,*,op,slot,nonce,index,with_audio):
        if not data.startswith(PFX+b'\x60'):raise ValueError('Malformed')
        if data[5]!=op or data[6:8]!=bytes((nonce&127,nonce>>7)) or data[8]!=0 or data[9:11]!=bytes((index&127,index>>7)):
            raise ValueError('Stale/wrong-session BBX2 acknowledgement')
        if len(data)!=(77 if with_audio else 13):raise ValueError('Malformed length')
        return data[11],data[12:44] if with_audio else b''

def ack(op,nonce,index,status,blob=b''):
    hdr=PFX+b'\x60'+bytes((op,nonce&127,nonce>>7,0,index&127,index>>7,status))
    return hdr + (blob+bytes(33) if blob else bytes(1))

class FakeIn:
    def __init__(self):self.queue=[]
    def iter_pending(self):
        result=list(self.queue);self.queue.clear();return result

class FakeOut:
    def __init__(self, rx, audio):self.rx=rx;self.audio=audio;self.sent=[];self.forced_status=None
    def send(self,msg):
        op,index0,index1,n0,n1=bytes(msg.data)
        nonce=n0|(n1<<7);index=index0|(index1<<7)
        self.sent.append((op,index))
        status={0x20:0,0x26:1,0x27:1,0x28:2}[op]
        if self.forced_status is not None:status=self.forced_status
        payload=self.audio[index*32:(index+1)*32] if op==0x27 and status==1 else b''
        self.rx.queue.append(SimpleNamespace(type='sysex',data=ack(op,nonce,index,status,payload)))

MIDO=SimpleNamespace(Message=lambda kind,data:SimpleNamespace(type=kind,data=data))

class BK6Tests(unittest.TestCase):
    def test_opcode_whitelist_ast_and_no_destructive_wire_access(self):
        tree=ast.parse(SCRIPT.read_text())
        names={x.attr for x in ast.walk(tree) if isinstance(x,ast.Attribute) and isinstance(x.value,ast.Name) and x.value.id=='wire'}
        self.assertFalse(names.intersection({'BEGIN','DATA','VERIFY','COMMIT','ABORT'}))
        self.assertIn('READ_BEGIN',names)
        self.assertIn('READ_END',names)
        self.assertIn('CAPS',names)
        self.assertIn('READ',names)
        self.assertNotIn('subprocess',SCRIPT.read_text())

    def test_references_exactly_equal(self):
        data=bytes(range(256))*300
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'A.ulaw').write_bytes(data)
            (p/'A.json').write_text('{}')
            (p/'BI.ulaw').write_bytes(data)
            with patch.multiple(bj,SOURCE=p/'A.ulaw',MANIFEST=p/'A.json',BI_READBACK=p/'BI.ulaw',SOURCE_SHA=hashlib.sha256(data).hexdigest(),SOURCE_CRC=f'{zlib.crc32(data)&0xffffffff:08x}'):
                self.assertEqual(bj.verify_local(),data)

    def test_modified_stagebi_reference_rejected_before_midi(self):
        data=bytes(range(256))*300
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'A.ulaw').write_bytes(data)
            (p/'A.json').write_text('{}')
            (p/'BI.ulaw').write_bytes(data[:-1]+b'\x01')
            with patch.multiple(bj,SOURCE=p/'A.ulaw',MANIFEST=p/'A.json',BI_READBACK=p/'BI.ulaw',SOURCE_SHA=hashlib.sha256(data).hexdigest(),SOURCE_CRC=f'{zlib.crc32(data)&0xffffffff:08x}'):
                with self.assertRaises(bj.StopBK6):bj.verify_local()

    def test_offline_check_never_opens_midi(self):
        with patch.object(bj,'verify_local',return_value=b'x'*76800),patch.object(bj,'load_wire',return_value=StubWire),patch.object(bj,'get_device',side_effect=AssertionError('MIDI opened')):
            self.assertEqual(bj.run(['--check']),0)

    def test_missing_port_sends_no_midi(self):
        with patch.object(bj,'verify_local',return_value=b'x'*76800),patch.object(bj,'load_wire',return_value=StubWire),patch.object(bj,'get_device',side_effect=AssertionError('MIDI opened')),patch('builtins.input',side_effect=AssertionError('must not ask for reboot')):
            self.assertEqual(bj.run(['--verify']),2)

    def test_live_readback_2400_chunks_exact(self):
        audio=bytes(range(256))*300
        rx=FakeIn();tx=FakeOut(rx,audio)
        obtained=bj.read_physical(rx,tx,MIDO,StubWire,43)
        self.assertEqual(obtained,audio)
        self.assertEqual(tx.sent[0],(0x20,0))
        self.assertEqual(tx.sent[1],(0x26,0))
        self.assertEqual(tx.sent[-1],(0x28,0))
        self.assertEqual(len(tx.sent),2403)
        self.assertTrue(all(op in (0x20,0x26,0x27,0x28) for op,_ in tx.sent))
        self.assertEqual([i for op,i in tx.sent if op==0x27],list(range(2400)))

    def test_bad_read_ack_refused(self):
        rx=FakeIn();tx=FakeOut(rx,b'\x00'*76800);tx.forced_status=3
        with self.assertRaisesRegex(bj.StopBK6,'LOCKED'):
            bj.exchange(rx,tx,MIDO,StubWire,StubWire.READ,43,index=0,timeout=0.1)

    def test_forbidden_opcode_cannot_be_transmitted(self):
        rx=FakeIn();tx=FakeOut(rx,b'\x00'*76800)
        with self.assertRaisesRegex(bj.StopBK6,'Forbidden'):
            bj.exchange(rx,tx,MIDO,StubWire,0x21,43)
        self.assertEqual(tx.sent,[])

    def test_post_reboot_mismatch_rejected(self):
        audio=bytes(range(256))*300
        with patch.multiple(bj,SOURCE_SHA=hashlib.sha256(audio).hexdigest(),SOURCE_CRC=f'{zlib.crc32(audio)&0xffffffff:08x}'):
            self.assertEqual(bj.verify_bytes(audio,audio)['bytes'],76800)
            with self.assertRaisesRegex(bj.StopBK6,'MISMATCH'):
                bj.verify_bytes(audio,audio[:-1]+b'\x01')

    def test_report_is_add_only_and_contains_human_confirmation_caveat(self):
        audio=b'\x13'*76800
        with tempfile.TemporaryDirectory() as temp,patch.object(bj,'OUTPUT',Path(temp)):
            result={'bytes':76800,'sha256':hashlib.sha256(audio).hexdigest(),'crc32':f'{zlib.crc32(audio)&0xffffffff:08x}'}
            bj.save_report(audio,result,'Felucca')
            outputs=list(Path(temp).glob('*.json'))
            self.assertEqual(len(outputs),1)
            document=json.loads(outputs[0].read_text())
            self.assertIn('Post FM805 -> FM806',document['trial_context'])
            self.assertIn('READ_END',document['safety'])
            self.assertEqual(len(list(Path(temp).glob('*.ulaw'))),1)

    def test_target_identity_is_fm806(self):
        self.assertEqual(bj.IDENTITY,'FM-1_806')
        self.assertTrue(bj.classify_error('Device returned NOT_READY for READ-ONLY opcode 0x26').startswith('NOR_READ_BEGIN_REFUSED'))

    def test_readonly_failure_report_never_includes_private_audio(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(bj,'OUTPUT',Path(tmp)):
            bj.save_failure('Device returned NOT_READY for READ-ONLY opcode 0x26','Felucca')
            reports=list(Path(tmp).glob('*.json'))
            self.assertEqual(len(reports),1)
            data=json.loads(reports[0].read_text())
            self.assertEqual(data['stage'],'BK6')
            self.assertEqual(data['device_target'],'FM-1_806')
            self.assertTrue(data['no_write_or_erase_operations'])
            self.assertEqual(list(Path(tmp).glob('*.ulaw')),[])

    def test_no_reboot_prompt_and_no_write_opcode_whitelist(self):
        src=SCRIPT.read_text()
        self.assertNotIn('REBOOTED FM805',src)
        self.assertNotIn('wire.BEGIN',src)
        self.assertNotIn('wire.DATA',src)
        self.assertNotIn('wire.COMMIT',src)
        self.assertNotIn('wire.ABORT',src)
        self.assertNotIn('wire.VERIFY',src)
        self.assertNotIn('fl_erase',src)
        self.assertNotIn('fl_prog',src)

if __name__=='__main__':unittest.main(verbosity=2)
