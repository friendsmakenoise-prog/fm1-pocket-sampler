"""Regression for B194 no silent full capture, one verified backup and CRC final."""
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch,Mock
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta194_crc_restore as f
import install_beta194_fm823_quick_restore_v1322 as installer

class Quick(unittest.TestCase):
    def test_drum_difference_stays_in_preview(self):
        target={"samples":dict.fromkeys("ABC",bytes(76800)),
                "dx7_bass":bytes(8192),"drum_raw":bytes(229376)}
        bank={0:1};drums={i:f.checksum(bytes(4096)) for i in range(56)}
        drums[3]^=1
        def read_source(project,job):
            (job/"source.bboyproj").write_bytes(b"fixture")
            return b"song",target,{"record_sha256":f.digest(b"song")}
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(f,"runtime_gate"),patch.object(f.old,"read_source",side_effect=read_source), \
             patch.object(f,"inventory",return_value=(bank,drums)),patch.object(f,"current_song",return_value=None), \
             patch.object(f.full_restore,"prepare") as slow:
            p=f.prepare("project",("sample_A","drums"),"port",folder)
            self.assertTrue(p.summary()["drum_audit_required"])
            self.assertEqual(p.changed,("sample_A","drums"))
            p=f.without_drums(p)
            self.assertEqual(p.selected,("sample_A",));self.assertEqual(p.drum_crcs,{})
            self.assertFalse(p.summary()["drum_audit_required"])
            self.assertTrue((p.backup_path/"transfer-timing.jsonl").is_file())
            slow.assert_not_called()
    def test_sample_one_read_then_upload_then_crc(self):
        data=bytes([23])*76800;previous=bytes(76800)
        a=f.ABC;w=SimpleNamespace(COUNT=2400,CAPS=1,BEGIN=2,DATA=3,VERIFY=4,COMMIT=5,
              STATUSES={"ok":0,"accepted":1,"verified":9})
        m=Mock();m.open_input.return_value.__enter__=Mock(return_value=Mock())
        m.open_output.return_value.__enter__=Mock(return_value=Mock())
        m.open_input.return_value.__exit__=Mock(return_value=False)
        m.open_output.return_value.__exit__=Mock(return_value=False)
        u=Mock();u._mido.return_value=m;events=[]
        def read(*args):events.append("read");return previous
        def query(*args):events.append("crc");return f.checksum(data if "commit" in events else previous)
        def exchange(rx,tx,mido,wire,slot,op,nonce,**kw):
            events.append({1:"caps",2:"begin",3:"data",4:"verify",5:"commit"}[op])
            return ({1:0,2:1,3:1,4:9,5:9}[op],b"")
        with tempfile.TemporaryDirectory() as td,patch.object(a,"prepare",return_value=data), \
             patch.object(a,"modules",return_value=(w,u)),patch.object(f.old.ram,"trusted_ports"), \
             patch.object(f.old.ram,"trusted_identity"),patch.object(a,"_read",side_effect=read), \
             patch.object(a,"_exchange",side_effect=exchange),patch.object(f,"query",side_effect=query), \
             patch.object(f,"packed_read") as packed:
            def confirm():
                events.append("confirm")
                self.assertEqual(next(Path(td).glob("Before A */A.ulaw")).read_bytes(),previous)
            receipt=f.write_sample("A",Path("source"),"port",f.checksum(previous),Path(td),confirm,lambda *a:None,f.digest(data))
            self.assertTrue(receipt["physical_crc_verified"]);self.assertFalse(receipt["byte_exact_readback"])
            self.assertEqual(events[:5],["read","crc","confirm","caps","begin"])
            self.assertEqual(events.count("data"),2400);self.assertEqual(events.count("read"),1)
            self.assertEqual(events[-3:],["verify","commit","crc"]);packed.assert_not_called()
    def test_ui_patch_against_signed_runtime_source(self):
        s=(ROOT/"companion"/installer.UI).read_text()
        s=installer.p.patch(installer.UI,s)
        s=installer.prior.patch(installer.UI,s,installer.SHA)
        out=installer.patch_ui(s)
        self.assertIn("bboy_beta194_crc_restore as restore",out)
        self.assertIn("restore.without_drums(value)",out)
        self.assertIn("No second download or byte-exact final readback",out)
        self.assertIn("Full independent before/after audit (slow)",out)
        for name in installer.WRITERS:
            patched=installer.patch_writer((ROOT/"companion"/name).read_text(),name)
            self.assertEqual(patched.count("time.sleep(.001)"),1)
            self.assertNotIn("time.sleep(.006)",patched)
if __name__=="__main__":unittest.main()
