"""B183 actual-owner SHA-pinned B176 generated C USB Tx audit regression.

All host-only synthetic C samples; do not invoke Mac/USB/firmware.
The real --native-b176 input is always checked by B178 independent SHA,
linked ELF, app and memory hard-reserve gates before reading its C code.
"""
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts")]
import beta183_owner_b176_ota_tx_audit as audit
import beta183_fm821_bulk_read_native_review as model

OLD_LINKED_C=(
    "#include <stdint.h>\n"
    "static int b170_usb_service(void) {\n"
    "  if (frame[3]!=0x06u) return 0;\n"
    "  return ota_wire_send(out, 16);\n"
    "}\n"
    "static int b126_usb_service(void) {\n"
    "  if (frame[3]!=0x05u) return 0;\n"
    "  return ota_wire_send(out, 79);\n"
    "}\n"
    "static uint32_t ota_wire_send(const uint8_t *ptr, uint32_t len) {\n"
    "  return usb_midi_send(ptr,len);\n"
    "}\n"
    "static int ota_frame_get(const uint8_t **ptr,uint32_t *len) {\n"
    "  return 1;\n"
    "}\n"
    "static void ota_frame_done(void) {\n"
    "  return;\n"
    "}\n"
    "if (!(b170_usb_service() || b126_usb_service())) return;\n"
)

class B183ActualB176AuditTests(unittest.TestCase):
    def test_preserves_real_B174_06_lease_and_new_07_is_tentative(self):
        result=audit.scan_source(OLD_LINKED_C)
        self.assertTrue(result["legacy_0x05_and_0x06_dispatch_present"])
        self.assertEqual(result["candidate_0x07_references_total"],0)
        self.assertFalse(result["candidate_0x07_dispatch_collision_free_proven"])
        self.assertFalse(result["native_271_byte_TX_proven"])
        self.assertEqual(result["ota_wire_send_definitions"],1)
        self.assertEqual(result["ota_frame_get_definitions"],1)
        self.assertEqual(result["ota_frame_done_definitions"],1)
        self.assertTrue(any(z["ns_hex"]=="06"
                            for z in result["frame_namespace_checks"]))
        self.assertTrue(any(z["ns_hex"]=="05"
                            for z in result["frame_namespace_checks"]))

    def test_an_existing_07_dispatch_must_be_reported_as_collision(self):
        source=OLD_LINKED_C+(
            "static int previously_used_usb07(void) {\n"
            "  if (frame[3]==0x07u) return 1;\n"
            "  return 0;\n"
            "}\n")
        result=audit.scan_source(source)
        self.assertEqual(result["candidate_0x07_references_total"],1)
        self.assertEqual(result["candidate_0x07_frame_dispatch_collisions"][0]
                         ["ns_hex"],"07")

    def test_missing_legacy_06_auth_handler_stops(self):
        with self.assertRaisesRegex(audit.Stop,"0x06 restore"):
            audit.scan_source(
                "static int b126_usb_service(void){return 0;}\n"*8)

    def test_vendor_ota_function_absent_must_NOT_claim_271B_ready(self):
        reduced=OLD_LINKED_C.replace(
            "static uint32_t ota_wire_send(const uint8_t *ptr, uint32_t len) {\n"
            "  return usb_midi_send(ptr,len);\n"
            "}\n","")
        result=audit.scan_source(reduced)
        self.assertEqual(result["ota_wire_send_definitions"],0)
        self.assertFalse(result["native_271_byte_TX_proven"])

    def test_exact_source_zip_search_is_narrow_read_only_and_deterministic(self):
        with TemporaryDirectory() as root,TemporaryDirectory() as home:
            folder=Path(root)/(
                "hardware/ac791n/build/"
                "beta176_fm821_snapshot_cold_review/source-123")
            folder.mkdir(parents=True)
            exact=folder/audit.NAME
            exact.write_bytes(b"NOT A VALID B176 ZIP")
            other=folder/"B177_DO_NOT_FLASH.zip"
            other.write_bytes(b"irrelevant")
            got=audit.discover(Path(root),Path(home))
            self.assertEqual(got,[exact])
            self.assertEqual(exact.read_bytes(),b"NOT A VALID B176 ZIP")
            self.assertEqual(other.read_bytes(),b"irrelevant")

    def test_unauthenticated_zip_C_can_never_be_accepted(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)/audit.NAME
            p.write_bytes(b"FAKE ZIP contents")
            with self.assertRaisesRegex(audit.Stop,"exact generated native"):
                with patch.object(audit.b178,"native_review",return_value={}):
                    audit.approved_zip(p)

    def test_actual_original_usb06_lease_source_is_git_blob_pinned(self):
        legacy=Path(ROOT/
            "hardware/ac791n/project/beta174_restore_auth_service.c")
        self.assertEqual(
            model.blob_hash(legacy.read_bytes()),
            model.ORIGINAL_LEGACY_BLOBS[legacy.name])
        self.assertTrue(model.check_sources())
        self.assertEqual(model.model()["new_0x07_read_only_namespace"],True)
        self.assertTrue(model.model()[
            "legacy_0x06_restore_authorisation_preserved_by_hash"])
        # Source-only check cannot certify future collisions or actual OTA.
        self.assertFalse(model.model()[
            "new_0x07_native_namespace_ambiguity_scanned_in_full_linked_source"])

if __name__=="__main__":
    unittest.main()
