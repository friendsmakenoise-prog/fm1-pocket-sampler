from __future__ import annotations
import importlib.util, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch,Mock

THIS=Path(__file__).resolve()
REPO=THIS.parents[2]
SCRIPT=REPO/'scripts/stagebk11m_sample_recovery.py'
spec=importlib.util.spec_from_file_location('bk11m_local',SCRIPT)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class BK11MTests(unittest.TestCase):
    def fake(self):return {'A':b'A'*m.BYTES,'B':b'B'*m.BYTES,'C':b'C'*m.BYTES}
    def folder(self,base,blobs):
        f=base/'backup';f.mkdir()
        for k,v in blobs.items():(f/(k+'.ulaw')).write_bytes(v)
        (f/'BK11M_Backup_Manifest.json').write_text(json.dumps(m.make_manifest(blobs)))
        return f
    def test_no_firmware_flash_or_automatic_restore(self):
        src=SCRIPT.read_text()
        self.assertNotIn('subprocess.',src)
        self.assertNotIn('M-UPGRADE',src)
        self.assertIn("modes.add_argument('--restore-blank'",src)
        self.assertIn("confirm=='RESTORE ABC TO FM810'",src)
        self.assertIn("readback_file=output",src)
    def test_original_fm808_backup_source_is_actually_live(self):
        src=SCRIPT.read_text()
        self.assertIn("mod=load_live('FM-1_808')",src)
        self.assertIn("mod=load_live('FM-1_810')",src)
        self.assertIn("b=live_read(mod,mido,port,slot)",src)
    def test_three_complete_slots_and_double_read_contract(self):
        x=self.fake();m.make_manifest(x)
        with self.assertRaises(m.Stop):m.make_manifest({'A':x['A']})
        with self.assertRaises(m.Stop):m.make_manifest({'A':b'', 'B':x['B'],'C':x['C']})
    def test_manifest_roundtrip_and_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            folder=self.folder(Path(d),self.fake())
            self.assertEqual(m.validate_backup(folder),self.fake())
            (folder/'B.ulaw').write_bytes(b'X'+b'B'*(m.BYTES-1))
            with self.assertRaises(m.Stop):m.validate_backup(folder)
    def test_reject_symlink_audio(self):
        with tempfile.TemporaryDirectory() as d:
            folder=self.folder(Path(d),self.fake())
            (folder/'C.ulaw').unlink()
            (folder/'C.ulaw').symlink_to(folder/'B.ulaw')
            with self.assertRaises(m.Stop):m.validate_backup(folder)
    def test_reject_manifest_identity_forgery(self):
        with tempfile.TemporaryDirectory() as d:
            folder=self.folder(Path(d),self.fake())
            p=folder/'BK11M_Backup_Manifest.json';doc=json.loads(p.read_text())
            doc['source_firmware_identity']='FM-1_805';p.write_text(json.dumps(doc))
            with self.assertRaises(m.Stop):m.validate_backup(folder)
    def test_classify_no_foreign_overwrite(self):
        expected=b'A'*m.BYTES
        self.assertEqual(m.classify('present',expected,expected),'already_matches')
        self.assertIn('blank_check',m.classify('missing',None,expected))
        with self.assertRaises(m.Stop):m.classify('present',b'B'*m.BYTES,expected)
        with self.assertRaises(m.Stop):m.classify('missing',b'',expected)
    def test_backup_requires_two_independent_equal_reads(self):
        sample=self.fake();fake_mod=object();fake_mido=object()
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'out';read=Mock(side_effect=[sample['A'],sample['A'],sample['B'],sample['B'],sample['C'],sample['C']])
            with patch.object(m,'local_candidate'),patch.object(m,'load_wire'),patch.object(m,'load_live',return_value=fake_mod),patch.object(m,'live_probe',return_value=fake_mido),patch.object(m,'live_read',read):
                folder=m.backup('Felucca',out)
            self.assertEqual(read.call_count,6)
            self.assertEqual(m.validate_backup(folder),sample)
    def test_backup_mismatch_refuses_manifest(self):
        sample=self.fake();read=Mock(side_effect=[sample['A'],b'X'*m.BYTES])
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'out'
            with patch.object(m,'local_candidate'),patch.object(m,'load_wire'),patch.object(m,'load_live',return_value=object()),patch.object(m,'live_probe',return_value=object()),patch.object(m,'live_read',read):
                with self.assertRaises(m.Stop):m.backup('Felucca',out)
            self.assertFalse(out.exists())
    def test_inspect_only_never_calls_upload(self):
        with tempfile.TemporaryDirectory() as d:
            folder=self.folder(Path(d),self.fake())
            mod=Mock()
            with patch.object(m,'local_candidate'),patch.object(m,'load_wire'),patch.object(m,'load_live',return_value=mod),patch.object(m,'live_probe',return_value=object()),patch.object(m,'read_current',side_effect=[('present',b'A'*m.BYTES),('missing',None),('present',b'C'*m.BYTES)]):
                m.post_update('Felucca',folder,False)
            mod.run.assert_not_called()
    def test_restore_requires_exact_explicit_phrase_before_midi(self):
        with tempfile.TemporaryDirectory() as d:
            folder=self.folder(Path(d),self.fake())
            with patch.object(m,'load_live') as load:
                with self.assertRaises(m.Stop):m.post_update('Felucca',folder,True,'WRONG')
                load.assert_not_called()
    def test_restore_blank_only_and_physical_readback(self):
        with tempfile.TemporaryDirectory() as d:
            folder=self.folder(Path(d),self.fake())
            mod=Mock()
            def upload(args):
                Path(args.readback_file).write_bytes(Path(args.audio).read_bytes())
            mod.run.side_effect=upload
            with patch.object(m,'local_candidate'),patch.object(m,'load_wire'),patch.object(m,'load_live',return_value=mod),patch.object(m,'live_probe',return_value=object()),patch.object(m,'read_current',side_effect=[('present',b'A'*m.BYTES),('missing',None),('present',b'C'*m.BYTES)]):
                m.post_update('Felucca',folder,True,'RESTORE ABC TO FM810')
            mod.run.assert_called_once()
            self.assertEqual(mod.run.call_args.args[0].slot,'B')
            self.assertEqual((folder/'FM810_Restored_B.ulaw').read_bytes(),self.fake()['B'])
    def test_restore_refuses_nonblank_foreign(self):
        with tempfile.TemporaryDirectory() as d:
            folder=self.folder(Path(d),self.fake());mod=Mock()
            with patch.object(m,'local_candidate'),patch.object(m,'load_wire'),patch.object(m,'load_live',return_value=mod),patch.object(m,'live_probe',return_value=object()),patch.object(m,'read_current',return_value=('present',b'Z'*m.BYTES)):
                with self.assertRaises(m.Stop):m.post_update('Felucca',folder,True,'RESTORE ABC TO FM810')
            mod.run.assert_not_called()
    def test_exact_uploaded_fwsc_local_candidate(self):
        path=Path('/mnt/data/FM1_BBoy_BK11L_FM-1_810_NOR_DX7_REVIEW_ONLY_DO_NOT_FLASH.fwsc')
        report=Path('/mnt/data/BK11L_FM810_Review_Report.json')
        if not path.is_file() or not report.is_file():self.skipTest('no uploaded FM810 fixture in this runtime')
        with patch.object(m,'REPO_FW',path),patch.object(m,'REPO_REPORT',report):
            self.assertEqual(m.local_candidate()['firmware_sha256'],m.FW810_SHA)

if __name__=='__main__':unittest.main()
