"""Hardware transport + desktop archive regressions; all offline; no real FM-1 needed."""
from __future__ import annotations
import hashlib,importlib.util,io,os,pathlib,struct,subprocess,sys,tempfile,types,unittest,zipfile,zlib
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'companion'))
sys.path.insert(0,str(ROOT/'hardware'/'ac791n'/'tools'))
import bboy_projectsync as sync
import bboy_projectfile as project
import beta72_sync_controls as gate


def record():
    b=bytearray(b'BBP1'+struct.pack('<HHIII',1,56,0,6,0)+bytes.fromhex('d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4')+struct.pack('<HH',7,0))
    for tag in range(1,8):b.extend(struct.pack('<HH',tag,7)+bytes([tag])*7)
    struct.pack_into('<I',b,8,len(b))
    struct.pack_into('<I',b,16,zlib.crc32(b)&0xffffffff)
    return bytes(b)


class Tests(unittest.TestCase):
    def setUp(self):self.raw=record()
    def test_parse_and_crc(self):
        v=sync.parse_bbp1(self.raw)
        self.assertEqual(v['sections'],[1,2,3,4,5,6,7]);self.assertEqual(v['generation'],6)
        for edit in (lambda d:d.__setitem__(56,77),lambda d:d.__setitem__(54,1)):
            b=bytearray(self.raw);edit(b)
            with self.assertRaises(ValueError):sync.parse_bbp1(bytes(b))
        with self.assertRaises(ValueError):sync.parse_bbp1(self.raw[:-1])
        with self.assertRaises(ValueError):sync.parse_bbp1(self.raw,b'\0'*32)

    def test_request_framing(self):
        for cmd in (0x10,0x11,0x12,0x13,0x14,0x15):
            p=sync.request(cmd,400,0 if cmd in (0x11,0x12,0x13) else None,
                           bytes(32) if cmd==0x13 else None)
            self.assertEqual(len(p),74 if cmd==0x13 else 10 if cmd in (0x11,0x12) else 8)
            self.assertEqual(sum(p)&127,127)

    def test_project_file_integrity_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as t:
            out=pathlib.Path(t)/'Beat.bboyproj'
            manifest=project.save_file(out,self.raw)
            self.assertFalse(manifest['embedded_bank'])
            restored,j=project.open_file(out)
            self.assertEqual(restored,self.raw)
            with self.assertRaises(FileExistsError):project.save_file(out,self.raw)
            other=pathlib.Path(t)/'tampered.bboyproj'
            with zipfile.ZipFile(out) as z,zipfile.ZipFile(other,'w') as w:
                for f in z.namelist():
                    content=z.read(f)
                    if f=='song.bbp1':content=content[:-1]+b'X'
                    w.writestr(f,content)
            with self.assertRaises(ValueError):project.open_file(other)
            outside=pathlib.Path(t)/'bad.bboyproj'
            with zipfile.ZipFile(outside,'w') as z:
                z.writestr('song.bbp1',self.raw)
                z.writestr('manifest.json','{}')
                z.writestr('../escape',b'x')
            with self.assertRaises(ValueError):project.open_file(outside)

    def test_full_stage_d_capacity_on_matching_compiled_structs(self):
        if not shutil_which('cc'):self.skipTest('C compiler absent')
        with tempfile.TemporaryDirectory() as t:
            dst=pathlib.Path(t)/'capacity'
            c=subprocess.run(['cc','-std=c11','-O0',
                '-I'+str(ROOT/'hardware/ac791n/project'),
                str(ROOT/'tests/beta72_stage_d_capacity_host.c'),'-o',str(dst)],
                capture_output=True,text=True)
            self.assertEqual(c.returncode,0,c.stdout+c.stderr)
            c=subprocess.run([str(dst)],capture_output=True,text=True)
            self.assertEqual(c.returncode,0,c.stdout+c.stderr)
            self.assertIn('COMPILED STAGE D MAX: 7473',c.stdout)
            self.assertLessEqual(7473,7616)

    def test_host_upload_with_empty_ram_and_ack_retries(self):
        from unittest.mock import patch
        class MockMessage:
            def __init__(self,kind,data=()):self.type=kind;self.data=tuple(data)
        messages=[]
        class RX:
            def iter_pending(self):
                got=messages[:];messages.clear();return got
        class TX:
            chunks=[];pending_len=0
            def send(self,msg):
                data=bytes(msg.data);op=data[4];nonce=data[5]|(data[6]<<7)
                idx=data[7]|(data[8]<<7) if len(data)>8 else 0
                payload=bytes.fromhex(sync.parse_bbp1(test_raw)['bank_sha256']) if op==0x10 else bytes(32)
                status=1 if op==0x10 else 0
                if op==0x12:self.pending_len=idx;replyindex=idx
                elif op==0x13:self.chunks.append(data);replyindex=idx+1
                elif op==0x14:replyindex=len(self.chunks)
                else:replyindex=0
                wire=bytearray(sync.PREFIX+bytes([op+0x40,nonce&127,nonce>>7,status,replyindex&127,replyindex>>7]))
                for b in payload:wire.extend([b>>4,b&15])
                wire.append(sync.crc7(wire));messages.append(MockMessage('sysex',wire))
        test_raw=self.raw
        with patch.dict(sys.modules,{'mido':types.SimpleNamespace(Message=MockMessage)}):
            sync._upload(RX(),TX(),test_raw,bytes.fromhex(sync.parse_bbp1(test_raw)['bank_sha256']))
        self.assertEqual(len(TX.chunks),(len(test_raw)+31)//32)

    def test_expected_device_wire_reply(self):
        body=bytearray(sync.PREFIX+bytes([0x50,2,3,0,14,0]))
        for x in range(32):body.extend([x>>4,x&15])
        body.append(sync.crc7(body))
        status,idx,payload=sync.response(bytes(body),0x10,(3<<7)|2)
        self.assertEqual((status,idx,payload),(0,14,bytes(range(32))))
        body[-1]^=1
        with self.assertRaises(ValueError):sync.response(bytes(body),0x10,(3<<7)|2)

    def test_sync_source_reversible_and_no_flash(self):
        src=(ROOT/'hardware/ac791n/project/bb72_project_sync.c').read_text()
        self.assertIn(gate.MARKER,src)
        for prohibited in ('fl_erase(', 'fl_prog(', 'fl_write(', 'ota_erase(', 'ota_prog('):
            self.assertNotIn(prohibited,src)
        self.assertIn('#define BB71_MAX_RECORD_BYTES 8192u',
                      (ROOT/'hardware/ac791n/project/bb71_project_format.h').read_text())
        parent=ROOT/'tests'/'fixture_stageG_generated.c'
        if parent.is_file():
            old=parent.read_text()
            self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),gate.PARENT_SHA)
            candidate=gate.one(gate.one(gate.one(old,
                'static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void);\n',
                'static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void);\n'+gate.DECL),
                gate.SRC_INCLUDE,gate.SRC_INCLUDE+gate.INC),gate.OLD,gate.NEW)
            self.assertEqual(gate.shadow_for_inherited(candidate),old)

    def test_actual_c_transport_and_codec(self):
        if not shutil_which('cc'):self.skipTest('no system C compiler installed')
        with tempfile.TemporaryDirectory() as t:
            p=pathlib.Path(t)/'sync_tests'
            cmd=['cc','-std=c11','-Wall','-Wextra','-Werror','-I'+str(ROOT/'hardware/ac791n/project'),
                 str(ROOT/'tests/beta72_usb_sync_host.c'),'-o',str(p)]
            c=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(c.returncode,0,c.stdout+c.stderr)
            result=subprocess.run([str(p)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('PASS:',result.stdout)


def shutil_which(name):
    import shutil
    return shutil.which(name)

if __name__=='__main__':unittest.main()
