"""Offline cross-version and musical save/restore regression for FM-1_752. No hardware I/O."""
from __future__ import annotations
import hashlib,importlib.util,os,pathlib,shutil,struct,subprocess,sys,tempfile,unittest,zlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'companion'))
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import bboy_projectsync as sync
import bboy_projectfile as project
import beta72_sync_controls as gate

def synthetic_legacy_record():
    # Public regression fixture: no real user song or sample data is bundled.
    b=bytearray(b'BBP1'+struct.pack('<HHIII',1,56,0,6,0)+bytes.fromhex(
        'd8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4')+
        struct.pack('<HH',7,0))
    for tag in range(1,8):
        b.extend(struct.pack('<HH',tag,7)+bytes([tag])*7)
    struct.pack_into('<I',b,8,len(b))
    struct.pack_into('<I',b,16,zlib.crc32(b)&0xffffffff)
    return bytes(b)

class MusicalSyncTests(unittest.TestCase):
    def test_synthetic_legacy_song(self):
        raw=synthetic_legacy_record()
        info=sync.parse_bbp1(raw)
        self.assertEqual(info['sections'],list(range(1,8)))
        self.assertEqual(len(raw),133)
        self.assertEqual(info['bank_sha256'],'d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4')
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'MyBeat_legacy.bboyproj'
            project.save_file(p,raw)
            read,_=project.open_file(p)
            self.assertEqual(read,raw)

    def test_valid_eight_section_record_and_fails_closed(self):
        src=synthetic_legacy_record()
        # Re-encode the existing seven sections as an 8-section record with real
        # FM and bass printed events; source sections remain byte-for-byte intact.
        ext=bytearray((1,3,0,4,0,4,0,4,7,12,0,0))
        for tick,key,gate,midi in ((0,7,12,57),(24,12,8,65),(48,7,12,57)):
            ext.extend(struct.pack('<HBBB',tick,key,gate,midi))
        for tick,key,gate in ((0,5,8),(24,3,11),(48,8,7),(72,2,16)):
            ext.extend(struct.pack('<HBB',tick,key,gate))
        self.assertEqual(len(ext),12+3*5+4*4)
        bb=bytearray(src)
        bb.extend(struct.pack('<HH',8,len(ext))+ext)
        struct.pack_into('<I',bb,8,len(bb))
        struct.pack_into('<H',bb,52,8)
        struct.pack_into('<I',bb,16,0)
        struct.pack_into('<I',bb,16,zlib.crc32(bb)&0xffffffff)
        found=sync.parse_bbp1(bytes(bb))
        self.assertEqual(found['sections'],list(range(1,9)))
        self.assertLess(len(bb),7616)
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'MyBeat_extended.bboyproj'
            project.save_file(p,bytes(bb))
            self.assertEqual(project.open_file(p)[0],bytes(bb))
        # Bad count with recomputed authenticated CRC must still be rejected.
        bb[-len(ext)+1]=255;bb[-len(ext)+2]=127
        struct.pack_into('<I',bb,16,0)
        struct.pack_into('<I',bb,16,zlib.crc32(bb)&0xffffffff)
        with self.assertRaisesRegex(ValueError,'ARP'):
            sync.parse_bbp1(bytes(bb))

    def test_exact_parent_source_and_new_late_bridge(self):
        parent=ROOT/'tests/fixture_stageG_generated.c'
        if parent.exists():
            g=parent.read_text()
            self.assertEqual(hashlib.sha256(g.encode()).hexdigest(),gate.PARENT_SHA)
        builder=(ROOT/'hardware/ac791n/tools/build_beta721_musical_sync.py').read_text()
        self.assertIn("TARGET='FM-1_752'",builder)
        self.assertIn('sync.shadow_for_inherited',builder)
        self.assertIn('bb721_arp_bridge.c',builder)
        for name in ['bb71_stage_d.c','bb721_arp_bridge.c','bb72_project_sync.c']:
            text=(ROOT/'hardware/ac791n/project'/name).read_text()
            for forbidden in ('fl_erase(', 'fl_prog(', 'fl_write(', 'ota_erase(', 'ota_prog('):
                self.assertNotIn(forbidden,text)

    def test_mac_launcher_checks_audio_and_midi(self):
        src=(ROOT/'companion'/'BBoyNativeHost.m').read_text()
        self.assertIn('mido, rtmidi',src)
        self.assertIn('if (midiOK && audioOK)',src)
        self.assertIn('midiFallback ?: fallback',src)
        self.assertEqual(sync.ID,'FM-1_752')

    def test_real_native_snapshot_roundtrip(self):
        if not shutil.which('cc'):self.skipTest('C compiler not installed')
        with tempfile.TemporaryDirectory() as d:
            out=pathlib.Path(d)/'native'
            run=subprocess.run(['cc','-std=c11','-O0','-I'+str(ROOT/'hardware/ac791n/project'),
                str(ROOT/'tests/beta721_native_musical_host.c'),'-o',str(out)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            p=subprocess.run([str(out)],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            self.assertIn('PASS:',p.stdout)

if __name__=='__main__':unittest.main()
