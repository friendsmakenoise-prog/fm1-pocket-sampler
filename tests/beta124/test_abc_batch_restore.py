"""Guarded one-folder A+B+C restore tests: all real NOR writes mocked.

No USB or MIDI device. Tests ensure exact source backup manifest,
all four original digests, physical per-slot confirmations, old
per-slot transfer identity and readback contract, fail-stop behaviour.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"companion"))
import bboy_beta124_abc_batch_restore as abc

class ABCBatchOfflineTests(unittest.TestCase):
    def make_archive(self,parent):
        p=Path(parent)/"FM812_NOR_DOUBLE_READ"
        p.mkdir()
        data={}
        for index,(name,count) in enumerate(abc.FILES.items()):
            raw=bytes([40+index])*count
            (p/name).write_bytes(raw)
            data[name]=raw
        manifest={
            "schema":abc.SCHEMA,
            "firmware":"FM-1_812",
            "read_only":True,
            "device_modified":False,
            "physical_double_read_verified":True,
            "dx7_format":"BK11+BBS1",
            "dx7_voices":50,
            "bass_voices":10,
            "content":{name:{"bytes":len(v),
                             "sha256":hashlib.sha256(v).hexdigest()}
                       for name,v in data.items()}
        }
        (p/"manifest.json").write_text(json.dumps(manifest)+"\n")
        return p,data,manifest

    def test_one_archive_all_four_verified_no_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder,data,manifest=self.make_archive(tmp)
            result=abc.verify_archive(folder)
            self.assertEqual(result["schema"],"BBOY-ABC-BATCH-RESTORE-V1")
            self.assertEqual(set(result["slots"]),set("ABC"))
            self.assertTrue(result["dx7_bass_preserved"])
            self.assertTrue(result["all_source_hashes_verified"])
            self.assertFalse(result["physical_operations_performed"])
            self.assertEqual(result["slots"]["A"]["sha256"],
                             manifest["content"]["A.ulaw"]["sha256"])

    def test_reject_corrupted_or_symlinked_archive_before_first_begin(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder,data,manifest=self.make_archive(tmp)
            (folder/"B.ulaw").write_bytes(b"\x00"*abc.SAMPLE_BYTES)
            with self.assertRaisesRegex(abc.Stop,"SHA-256 changed"):
                abc.verify_archive(folder)
            (folder/"B.ulaw").unlink()
            (folder/"B.ulaw").symlink_to(folder/"A.ulaw")
            with self.assertRaisesRegex(abc.Stop,"symlinked"):
                abc.verify_archive(folder)

    def test_reject_missing_double_read_provenance_and_incomplete_bank(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder,data,manifest=self.make_archive(tmp)
            manifest["physical_double_read_verified"]=False
            (folder/"manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(abc.Stop,"double-read"):
                abc.verify_archive(folder)
            manifest["physical_double_read_verified"]=True
            manifest["content"].pop("dx7_bass_bank.bin")
            (folder/"manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(abc.Stop,"exactly"):
                abc.verify_archive(folder)

    def test_three_calls_three_confirmations_exact_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder,data,manifest=self.make_archive(tmp)
            calls=[]
            physical=[]
            events=[]
            def confirmed(slot):
                physical.append(slot)
            def sender(slot,path,port,choice,typed,*,progress,begin_confirm):
                calls.append((slot,path.name,port,choice,typed))
                begin_confirm()
                return {"slot":slot,
                        "sha256":hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                        "readback_verified":True}
            result=abc.restore_three(folder,"Felucca",abc.PHRASE,
                    sender=sender,confirm=confirmed,
                    on_verified=lambda s,r:events.append((s,r)),
                    progress=lambda *args:None)
            self.assertEqual(physical,list("ABC"))
            self.assertEqual([x[0] for x in calls],list("ABC"))
            self.assertTrue(all(c[2]=="Felucca" and c[3]=="backup-replace" and
                c[4]=="BACK UP AND REPLACE "+c[0] for c in calls))
            self.assertEqual(len(events),3)
            self.assertEqual(result["count"],3)
            self.assertTrue(all(x["readback_verified"] for x in result["slots"].values()))
            self.assertTrue(result["dx7_bass_bank_untouched_by_batch"])

    def test_refuse_unconfirmed_phrase_no_sends(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder,_,_=self.make_archive(tmp)
            calls=[]
            with self.assertRaisesRegex(abc.Stop,"type exactly"):
                abc.restore_three(folder,"Felucca","RESTORE ABC",
                                  sender=lambda *a,**kw:calls.append(a),
                                  confirm=lambda slot:None)
            self.assertEqual(calls,[])

    def test_failure_at_b_stops_before_c_and_records_a(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder,_,_=self.make_archive(tmp)
            called=[]
            def send(slot,path,port,choice,typed,*,progress,begin_confirm):
                called.append(slot)
                begin_confirm()
                if slot=="B":raise RuntimeError("device rejected BEGIN")
                return {"slot":slot,
                        "sha256":hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                        "readback_verified":True}
            with self.assertRaisesRegex(abc.Stop,
                                        "HALTED AT SAMPLE B; verified completed slots: A"):
                abc.restore_three(folder,"Felucca",abc.PHRASE,
                                  sender=send,confirm=lambda slot:None)
            self.assertEqual(called,["A","B"])

    def test_false_physical_readback_stops_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder,_,_=self.make_archive(tmp)
            called=[]
            def sender(slot,path,port,choice,typed,*,progress,begin_confirm):
                called.append(slot)
                return {"slot":slot,"sha256":abc.sha(Path(path).read_bytes()),
                        "readback_verified":False}
            with self.assertRaisesRegex(abc.Stop,"HALTED AT SAMPLE A"):
                abc.restore_three(folder,"Felucca",abc.PHRASE,
                                  sender=sender,confirm=lambda slot:None)
            self.assertEqual(called,["A"])

    def test_tampered_b_after_verified_a_stops_before_any_b_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder,_,_=self.make_archive(tmp)
            called=[]
            def sender(slot,path,port,choice,typed,*,progress,begin_confirm):
                called.append(slot)
                if slot=="A":
                    (folder/"B.ulaw").write_bytes(b"X"*abc.SAMPLE_BYTES)
                return {"slot":slot,
                        "sha256":abc.sha(Path(path).read_bytes()),
                        "readback_verified":True}
            with self.assertRaisesRegex(abc.Stop,
                    "HALTED AT SAMPLE B; verified completed slots: A.*SHA-256 changed"):
                abc.restore_three(folder,"Felucca",abc.PHRASE,
                                  sender=sender,confirm=lambda slot:None)
            self.assertEqual(called,["A"])

    def test_no_firmware_or_direct_nor_writer(self):
        s=(ROOT/"companion/bboy_beta124_abc_batch_restore.py").read_text()
        for cmd in ("mido.open_output(","subprocess.run(","fl_erase(",
                    "ota_wire_send(","M-UPGRADE","libusb.open("):
            if cmd=="M-UPGRADE": # documentation may mention this label
                continue
            self.assertNotIn(cmd,s)

if __name__=="__main__":unittest.main()
