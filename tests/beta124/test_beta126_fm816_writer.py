"""FM816 writer source/firmware packaging and CRC-neutral host 0x05 codec tests."""
from __future__ import annotations
import hashlib
import json
import tempfile
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta126_fm816_drum_writer as builder
import beta134_fm816_resource_report as resources
import beta125_crc_neutral_drum as neutral
import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_wire as wire
import beta126_drum_swap as live
import test_fm814_distinct_identity as fixture

class FM816WriterParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.FM814IdentityOnlyTests.setUpClass()
        cls.fx=fixture.FM814IdentityOnlyTests()
        cls.bank=cls.fx.bank
        cls.parent=fw.rewrap(cls.fx.original,cls.fx.parent_logical,
                             fw.encrypt_flash(cls.fx.fake_fm813_plain()),"FM-1_812")
        original=(bytes.fromhex("04818000")+b"FM-1_994"+
                  builder.previous.BRIDGE_MARK+builder.MARK+b"FM-1_994"+
                  b"".join(cls.fx.rom.samples))
        cls.native=original.ljust(340288,b"\x11")
        assert len(cls.native)==340288
        with patch.object(builder.previous,"PARENT_FW_SHA",builder.sha(cls.parent)),\
             patch.object(builder.fm814,"BBD1_SHA",builder.sha(cls.bank)):
            cls.candidate,cls.manifest=builder.package(cls.parent,cls.native,cls.bank)
        _,parts=fw.parse(cls.candidate,"FM-1_816")
        cls.plain=fw.decrypt_flash(parts[0]["raw"])

    def test_exact_linkable_app_and_protected_content(self):
        self.assertEqual(builder.MAX_LINKED,builder.BASE-builder.APP-4096)
        self.assertEqual(self.manifest["firmware_identity"],"FM-1_816")
        self.assertTrue(self.manifest["write_capable_usb05_adapter_included"])
        self.assertFalse(self.manifest["flash_approved"])
        self.assertFalse(self.manifest["bootloader_power_cut_recovery_proven"])
        self.assertEqual(self.plain[builder.BASE:builder.BANK_END],self.bank)
        self.assertEqual(self.plain[:0x4000],self.fx.flash[:0x4000])
        self.assertEqual(self.plain[builder.END:],self.fx.flash[builder.END:])
        rows=be.section_rows(self.plain)
        self.assertEqual(rows["app"]["data_crc"],
                         fw.crc(self.plain[builder.APP:builder.END]))
        self.assertEqual(rows["area"]["data_crc"],
                         fw.crc(self.plain[0x4020:builder.END+be.CFG_LEN]))
        self.assertEqual(self.plain[builder.APP:builder.APP+len(self.native)],
                         self.native.replace(b"FM-1_994",b"FM-1_816"))

    def test_source_dispatch_only_adds_drum05(self):
        minimal=("HEADER\n"
                 '#include "beta101_abc_swap_service.c"\n'
                 "bk11j_usb_service()\n"
                 "        b124_drum_boot_mount(); /* valid BBD1 or original ROM drums */\n"
                 "stagebi_usb_service()\n"
                 "bk11k_boot_mount();\n")
        with patch.object(builder.previous,"transform",return_value=minimal):
            out=builder.build_source("ignored")
        self.assertIn('#include "beta126_drum_firmware.c"',out)
        self.assertIn("(b126_usb_service() || bk11j_usb_service())",out)
        self.assertIn("b126_capture_rom();",out)
        self.assertEqual(out.count("bk11j_usb_service()"),1)
        with patch.object(builder.previous,"transform",return_value=minimal.replace(
            "bk11j_usb_service()","some_other_service()")):
            with self.assertRaisesRegex(builder.Stop,"DX7"):
                builder.build_source("ignored")

    def test_source_identity_and_bank_sha_guards(self):
        with self.assertRaises(builder.Stop):
            builder.package(self.parent,self.native.replace(b"FM-1_994",b"FM-1_813"),
                            self.bank)
        with self.assertRaises(builder.Stop):
            builder.package(self.parent,self.native[:-4],self.bank[:-1])
        with patch.object(builder.previous,"PARENT_FW_SHA",builder.sha(self.parent)),\
             patch.object(builder.fm814,"BBD1_SHA",builder.sha(self.bank)):
            with self.assertRaisesRegex(builder.Stop,"over limit"):
                builder.package(self.parent,self.native.ljust(builder.MAX_LINKED+4,b"\x11"),self.bank)

    def test_wire_packet_readback_and_source_pad_geometry(self):
        self.assertEqual(sum(wire.COUNTS),54)
        self.assertEqual(wire.VOICES,drums.KEY_TO_VOICE)
        self.assertEqual(list(wire.sector_for_voice(6)),[17,18])
        self.assertEqual([n for n in range(56) if wire.allowed(2,n)],
                         [0,1,17,18])
        for op,data in ((wire.CAPS,b""),(wire.BEGIN,b"1234"),
                        (wire.SELECT,b"12345678"),
                        (wire.DATA,b"\x87"*32)):
            p=wire.packet(op,315,slot=2,payload=data)
            self.assertEqual(len(p),12+2*len(data))
            self.assertEqual(sum(p)&127,127)
            self.assertTrue(all(x<128 for x in p))
        with self.assertRaises(wire.DrumWireError):
            wire.packet(wire.SELECT,315,slot=2,payload=b"1234")
        with self.assertRaises(wire.DrumWireError):
            wire.packet(wire.DATA,315,index=128,payload=b"\x22"*32)

    def test_write_client_requires_explicit_fm816_risk_consent(self):
        kit=self.fx.kit.replace_key(2,b"\x92"*1000,"PAD02")
        transition=wire.build_transition(self.plain,kit,2)
        with self.assertRaisesRegex(live.Stop,"risk confirmation"):
            live.send(transition,"Felucca","NO")
        self.assertEqual(live.IDENTITY,"FM-1_816")

    def test_source_sector_backup_files_created_before_any_hardware_begin(self):
        kit=self.fx.kit.replace_key(2,b"\xA9"*900,"PAD02")
        transition=wire.build_transition(self.plain,kit,2)
        raw={sector.index:sector.old for sector in transition.modified}
        with tempfile.TemporaryDirectory() as temp:
            folder=live._archive_before_begin(transition,raw,Path(temp))
            self.assertEqual((folder/"old_drums.bbd1").read_bytes(),
                             transition.old_bank)
            self.assertEqual((folder/"new_drums_expected.bbd1").read_bytes(),
                             transition.new_bank)
            self.assertEqual(len(list(folder.glob("old_sector_*.bin"))),
                             len(transition.modified))
            self.assertFalse((folder/"physical_transfer_receipt.json").exists())

    def test_end_to_end_one_pad_target_encryption_and_ledger(self):
        kit=self.fx.kit.replace_key(2,b"\x92"*1000,"PAD02")
        plan=wire.build_transition(self.plain,kit,2)
        self.assertEqual(plan.key,2)
        self.assertTrue(plan.proof["crc16_unchanged"])
        self.assertEqual([x.index for x in plan.modified[-2:]],[0,1])
        self.assertEqual(set(x.index for x in plan.modified),
                         {0,1,17,18} if 18 in [s.index for s in plan.modified]
                         else {0,1,17})
        self.assertTrue(all(wire.allowed(2,x.index) for x in plan.modified))
        self.assertTrue(all(x.old!=x.new for x in plan.modified))
        frames=list(plan.upload_frames(765))
        self.assertEqual(len(frames),3+len(plan.modified)*130)
        self.assertTrue(frames[0].startswith(wire.PFX+bytes([wire.CAPS])))
        self.assertTrue(frames[-1].startswith(wire.PFX+bytes([wire.VERIFY])))
        self.assertFalse(plan.proof["power_loss_atomic"])
        new_app,_=neutral.make_crc_neutral(
            self.plain[neutral.APP:neutral.APP_END],kit,2)
        self.assertEqual(neutral.crc16(self.plain[neutral.APP:neutral.APP_END]),
                         neutral.crc16(new_app))


class FM816ReviewReportCompatibility(unittest.TestCase):
    def test_native_link_report_has_identity_and_passes_independent_audit(self):
        """Actual report serialization, with the native linker safely mocked."""
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            project=root/"hardware/ac791n/project"
            project.mkdir(parents=True)
            (project/"beta126_drum_firmware.c").write_text("fake nonlinked source")
            (project/"beta126_drum_wire_core.h").write_text("fake nonlinked header")
            # Simulate a valid linked marker/size/RAM report, NEVER a device link.
            binary=(b"FM-1_994"*2+builder.previous.BRIDGE_MARK+
                    builder.MARK).ljust(345424,b"\x5cx00")
            def fake_link(_root,output,_source,meta):
                (output/builder.LINKED).write_bytes(binary)
                meta.update(result="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
                            ram_remaining=3504)
            with patch.object(builder.previous,"verified_parent",return_value="parent"),\\
                 patch.object(builder,"build_source",return_value="source"),\\
                 patch.object(builder.previous,"stage_fm812_validator",
                              return_value="validator-sha"),\\
                 patch("stagebk9_factory_free.actual_link",side_effect=fake_link):
                builder.build(root,link=True)
            output=root/builder.OUTPUT
            report_file=output/builder.REPORT
            raw=json.loads(report_file.read_text())
            self.assertEqual(raw["firmware_identity"],"FM-1_816")
            self.assertEqual(raw["status"],"MAC JIELI LINK PASS; WRITER REVIEW ONLY")
            self.assertIs(raw["flash_approved"],False)
            self.assertIs(raw["device_access"],False)
            measured=resources.audit_local_report(report_file)
            self.assertEqual(measured["native_linked_app_bytes"],345424)
            self.assertEqual(measured["app_to_BBD1_gap_bytes"],6544)
            self.assertEqual(measured["static_ram_remaining_bytes"],3504)
            self.assertFalse((output/builder.FIRMWARE).exists())

if __name__=="__main__":
    unittest.main()
