import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import types
import unittest
import zipfile
import zlib

BASE=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(BASE/'companion'))
import bboy_ram_backup_803 as b


def make_record(gen=7,mix=78):
    sections=[]
    for tag in range(1,9):
        if tag==5:payload=bytes(mix)
        elif tag==8:payload=b'\x01'+b'\0'*11
        else:payload=bytes((tag,))
        sections.append(struct.pack('<HH',tag,len(payload))+payload)
    record=bytearray(56)
    record[:4]=b'BBP1'
    record+=b''.join(sections)
    struct.pack_into('<HHII',record,4,1,56,len(record),gen)
    record[20:52]=bytes.fromhex(b.BBP_BANK)
    struct.pack_into('<H',record,52,8)
    struct.pack_into('<I',record,16,zlib.crc32(record[:16]+b'\0'*4+record[20:])&0xffffffff)
    return bytes(record)


def reply(op,nonce,status,index,payload=b''):
    raw=bytearray(b.PREFIX+bytes((op+0x40,nonce&127,nonce>>7,status,index&127,index>>7)))
    for byte in payload.ljust(32,b'\0'):
        raw.extend((byte>>4,byte&15))
    raw.append((127-sum(raw)%128)&127)
    assert len(raw)==75
    return bytes(raw)

class Message:
    def __init__(self,kind=None,*,data=None):self.type=kind;self.data=bytes(data or ())

class DummyMido:
    Message=Message
    def __init__(self,record):self.record=record
    def open_input(self,name):return Link(self.record)
    def open_output(self,name):return Link(self.record)

class Link:
    def __init__(self,record):self.record=record;self.pending=[];self.type='sysex'
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def send(self,msg):
        op=msg.data[4];nonce=msg.data[5]|msg.data[6]<<7
        idx=(msg.data[7]|msg.data[8]<<7) if op==0x11 else 0
        status=1 if self.record is None and op==0x10 else 0
        size=len(self.record) if self.record is not None and op==0x10 else idx
        data=(bytes.fromhex(b.BBP_BANK) if op==0x10 else
              self.record[idx*32:(idx+1)*32] if self.record is not None else b'')
        self.pending.append(Message('sysex',data=reply(op,nonce,status,size,data)))
    def iter_pending(self):
        a=self.pending[:];self.pending.clear();return iter(a)

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref=BASE/'hardware/ac791n/reference/FM803_authenticated_playable.fwsc'
    def test_reference_audio_all_three(self):
        image=self.ref.read_bytes()
        self.assertEqual(b.sha(image),b.FIRMWARE_SHA)
        a=b.original_audio_from_firmware(image)
        self.assertEqual(''.join(sorted(a)),'ABC')
        self.assertEqual([len(a[k]) for k in 'ABC'],[76800]*3)
        self.assertEqual([b.sha(a[k]) for k in 'ABC'],[b.AUDIO_SHA[k] for k in 'ABC'])
    def test_bad_image_fails(self):
        bad=bytearray(self.ref.read_bytes());bad[-300]^=1
        with self.assertRaises(ValueError):b.original_audio_from_firmware(bytes(bad))
    def test_record_validation(self):
        valid=make_record(9)
        self.assertEqual(b.parse_bbp1(valid)['generation'],9)
        altered=bytearray(valid);altered[-1]^=0x40
        with self.assertRaisesRegex(ValueError,'CRC'):b.parse_bbp1(bytes(altered))
        with self.assertRaisesRegex(ValueError,'incompatible BBP1'):b.parse_bbp1(make_record(9,mix=77)[:70])
        with self.assertRaisesRegex(ValueError,'mixer/FX'):b.parse_bbp1(make_record(9,mix=77))
        with self.assertRaises(ValueError):b.parse_bbp1(make_record(0))
    def test_packets_only_read(self):
        for op in [0x10,0x11]:
            p=b.packet(op,1234,0 if op==0x11 else None)
            self.assertEqual(p[4],op)
            self.assertEqual(sum(p)%128,127)
        for forbidden in (0x12,0x13,0x14,0x15,0x18):
            with self.assertRaisesRegex(ValueError,'Read-only'):b.packet(forbidden,1)
    def test_response_corruption(self):
        p=reply(0x11,1234,0,3,b'123')
        self.assertEqual(b.parse_reply(p,0x11,1234)[:2],(0,3))
        broken=bytearray(p);broken[-1]^=1
        with self.assertRaisesRegex(ValueError,'malformed'):b.parse_reply(bytes(broken),0x11,1234)
        with self.assertRaises(ValueError):b.parse_reply(p,0x11,1235)
    def test_backup_archive_and_verify(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'Great Song.bboybackup'
            r=make_record()
            result=b.archive_backup(path,r,firmware_path=self.ref)
            self.assertTrue(result['complete_and_verified']);self.assertEqual(result['audio_bytes'],230400)
            self.assertEqual(b.verify_archive(path)['record']['generation'],7)
            self.assertTrue(path.is_file())
            with self.assertRaisesRegex(ValueError,'never overwrite'):
                b.archive_backup(path,r,firmware_path=self.ref)
            with zipfile.ZipFile(path) as z:
                self.assertEqual(z.read('song.bbp1'),r)
                self.assertEqual(set(z.namelist()),{'manifest.json','song.bbp1','audio/A.ulaw',
                  'audio/B.ulaw','audio/C.ulaw','firmware/FM1_BBoy_803.fwsc'})
    def test_archive_tamper_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'Original.bboybackup';b.archive_backup(path,make_record(),firmware_path=self.ref)
            replacement=Path(folder)/'Bad.bboybackup'
            with zipfile.ZipFile(path) as z, zipfile.ZipFile(replacement,'w') as dst:
                for name in z.namelist():
                    data=z.read(name)
                    if name=='song.bbp1':data=data[:-1]+bytes((data[-1]^1,))
                    dst.writestr(name,data)
            with self.assertRaisesRegex(ValueError,'corruption'):
                b.verify_archive(replacement)
    def test_live_protocol_no_write_and_fw_gate(self):
        record=make_record(12)
        class PortList:inputs=['FM Input'];outputs=['FM Output']
        calls=[]
        def probe(inp,out,timeout=3.):calls.append(('identity',inp,out));return b.IDENTITY
        # Each open_input/out returns a shared link; pending answers come from TX to RX.
        class SharedMido:
            Message=Message
            def __init__(self,rec):self.rx=Link(rec)
            def open_input(self,name):return self.rx
            def open_output(self,name):return self.rx
        md=SharedMido(record)
        mod=types.ModuleType('bboy_usb')
        mod.list_ports=lambda:PortList
        mod.probe_identity=probe
        mod._mido=lambda:md
        old=sys.modules.get('bboy_usb');sys.modules['bboy_usb']=mod
        try:
            got,info=b.read_live('FM Input','FM Output')
            self.assertEqual(got,record)
            self.assertEqual(info['generation'],12)
            self.assertEqual(calls[0][0],'identity')
            mod.probe_identity=lambda *a,**k:'FM-1_790'
            with self.assertRaisesRegex(ValueError,'exact FM-1_803'):
                b.read_live('FM Input','FM Output')
            md.rx.record=None;mod.probe_identity=probe
            self.assertEqual(b.read_live('FM Input','FM Output'),(None,None))
        finally:
            if old is None:del sys.modules['bboy_usb']
            else:sys.modules['bboy_usb']=old
    def test_gui_contains_gated_backup(self):
        source=(BASE/'companion/bboy_crate.py').read_text()
        self.assertIn('self._backup_armed_generation',source)
        self.assertIn("meta['generation']<=previous",source)
        self.assertIn('ARCHIVE' if False else 'archive_backup(dst,record',source)
        self.assertNotIn('bboy_projectsync.send_to_device',source)
    def test_installer_clone_pins_and_preserves_previous_app(self):
        import plistlib
        import subprocess
        import zlib
        expected=json.loads((BASE/'tests/stageBB/stageba_expected_sources.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            previous=Path(tmp)/'Original.app'
            runtime=previous/'Contents/Resources/CompanionRuntime'
            runtime.mkdir(parents=True)
            for name,digest in expected.items():
                body=zlib.decompress((BASE/'tests/stageBB/fixtures'/(name+'.zlib')).read_bytes())
                self.assertEqual(hashlib.sha256(body).hexdigest(),digest)
                (runtime/name).write_bytes(body)
            title="root.title('B-BOY // THE CRATE · Companion 0.14.38 · FM-1_803 USB Lab')\n"
            (runtime/'bboy_companion.py').write_text(title)
            with (previous/'Contents/Info.plist').open('wb') as f:
                plistlib.dump({'CFBundleIdentifier':'org.bboy.test'},f)
            new=Path(tmp)/'New.app'
            command=[sys.executable,str(BASE/'scripts/install-companion-fm803-v1439.py'),
                     '--source-app',str(previous),'--destination-app',str(new)]
            for mode in ('--check','--install'):
                res=subprocess.run(command+[mode],capture_output=True,text=True)
                self.assertEqual(res.returncode,0,res.stderr)
            self.assertTrue((new/'Contents/Resources/CompanionRuntime/bboy_ram_backup_803.py').is_file())
            self.assertEqual((runtime/'bboy_companion.py').read_text(),title)
            self.assertIn('0.14.39',(new/'Contents/Resources/CompanionRuntime/bboy_companion.py').read_text())
            with (new/'Contents/Info.plist').open('rb') as f:
                self.assertEqual(plistlib.load(f)['CFBundleIdentifier'],'org.bboy.test.backup1439')
            again=subprocess.run(command+['--install'],capture_output=True,text=True)
            self.assertNotEqual(again.returncode,0,'installer must never overwrite existing app')


if __name__=='__main__':unittest.main()
