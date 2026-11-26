"""Offline project/FX audit regression, synthetic fixture only."""
import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib
import struct
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta183_fm821_project_backup_audit as audit
from test_beta137_future_project_backup import valid_record

class ProjectAuditTests(unittest.TestCase):
    def test_project_fx_and_abc_match(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            files={}
            h=hashlib.sha256()
            for name in ("A.ulaw","B.ulaw","C.ulaw"):
                data=bytes(76800)
                (root/name).write_bytes(data)
                files[name]={"sha256":hashlib.sha256(data).hexdigest()}
                h.update(data)
            record,_=valid_record()
            data=bytearray(record)
            data[20:52]=h.digest()
            data[16:20]=bytes(4)
            struct.pack_into("<I",data,16,zlib.crc32(data)&0xffffffff)
            target=root/"song.bboyproj"
            audit.projects.save_file(target,bytes(data))
            with patch.object(audit.backup,"verify_snapshot",return_value={"files":files}):
                result=audit.inspect(target,root)
                self.assertTrue(result["fx"]["fx_included"])
                self.assertTrue(result["project_fingerprint_matches_snapshot_ABC_bytes"])
                self.assertFalse(result["target_firmware_restore_proven"])
                # A different valid song fingerprint is reported, not rewritten.
                other=root/"other.bboyproj"
                audit.projects.save_file(other,record)
                self.assertFalse(audit.inspect(other,root)["project_fingerprint_matches_snapshot_ABC_bytes"])
                (root/"A.ulaw").write_bytes(b"x")
                with self.assertRaisesRegex(ValueError,"changed"):audit.inspect(target,root)
    def test_fixed_native_tag_is_not_live_audio_hash(self):
        result=audit.classify_bank_tag(audit.B183_FIXED_BANK_TAG,"a"*64)
        self.assertTrue(result["project_matches_B183_fixed_bank_tag"])
        self.assertFalse(result["project_fingerprint_matches_snapshot_ABC_bytes"])
        self.assertFalse(result["fixed_tag_proves_actual_audio_match"])
        self.assertFalse(result["original_project_audio_pairing_independently_proven"])
        other=audit.classify_bank_tag("b"*64,"b"*64)
        self.assertFalse(other["project_matches_B183_fixed_bank_tag"])
        self.assertTrue(other["project_fingerprint_matches_snapshot_ABC_bytes"])

    def test_missing_project_refused(self):
        with TemporaryDirectory() as td:
            with self.assertRaises(ValueError):audit.inspect(Path(td)/"none.bboyproj",td)

if __name__=="__main__":unittest.main()
