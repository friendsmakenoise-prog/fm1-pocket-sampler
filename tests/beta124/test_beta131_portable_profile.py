"""Portable B-BOY sound profiles — no flash address/protocol dependency.

Synthetic physical source captures pass through verified FM816 backup
format, then standalone portable profile export and checksum/pad WAV
validation. The target firmware adapter is a separate mandatory
capability and MUST NOT auto-enable physical writes.

No MIDI, USB, NOR erase, firmware update or app install in these tests.
"""
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import bboy_beta129_profiles as snapshots
import bboy_beta131_portable_profile as portable
import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_plan as plan
import test_beta129_profiles as fixture

class PortableProfile(fixture.FM816Profiles):
    def test_export_to_separate_logical_archive_without_original_nor_flash(self):
        source=snapshots.save_snapshot(self.root,"Main",self.data)
        original={p.name:p.read_bytes() for p in source.iterdir() if p.is_file()}
        target=self.root.parent/("BBOY portable "+self.root.name)
        self.assertFalse(target.exists())
        try:
            result=portable.export(source,target)
            self.assertEqual(result,target)
            report=portable.verify(target)
            self.assertEqual(report["format"],portable.FORMAT)
            self.assertFalse(report["flash_addresses_in_profile"])
            self.assertEqual(report["source_firmware_identity"],"FM-1_816")
            self.assertEqual(len(report["drum_pads"]),16)
            self.assertEqual(len(report["files"]),36)
            self.assertEqual({p.name:p.read_bytes() for p in source.iterdir()
                              if p.is_file()},original)
            self.assertFalse((target/"drums_raw_encrypted.bin").exists())
            self.assertFalse((target/"drums.bbd1").exists())
            self.assertFalse((target/"FM816.fwsc").exists())
            # Physical Pad 02 = internal voice 6, not 2: retain mapping.
            voice=drums.KEY_TO_VOICE[1]
            pad=report["drum_pads"][1]
            self.assertEqual(pad["physical_key"],2)
            self.assertEqual(pad["rate_hz"],drums.RATES[voice])
            self.assertEqual(pad["name"],self.fx.plain and
                             drums.SAMPLE_NAMES[voice])
            self.assertEqual((target/"drums/pad_02.ulaw").read_bytes(),
                             self.fx.plain and
                             snapshots.current.kit_from_bank(self.plain_bank).samples[voice])
            self.assertTrue((target/"drums/pad_02.wav").read_bytes().startswith(b"RIFF"))
            with self.assertRaisesRegex(portable.Stop,"NEW empty"):
                portable.export(source,target)
        finally:
            import shutil
            if target.exists():shutil.rmtree(target)

    def test_exact_content_damaged_fails_without_side_effects(self):
        source=snapshots.save_snapshot(self.root,"Main",self.data)
        dest=self.root/"portable"
        portable.export(source,dest)
        suspect=dest/"drums/pad_03.wav"
        raw=suspect.read_bytes()
        suspect.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaisesRegex(portable.Stop,"SHA-256"):
            portable.verify(dest)
        suspect.write_bytes(raw)
        self.assertEqual(portable.verify(dest)["format"],portable.FORMAT)
        (dest/"drums"/"unknown-file.txt").write_text("bad")
        with self.assertRaisesRegex(portable.Stop,"unreported"):
            portable.verify(dest)

    def test_compatibility_contract_is_separate_and_never_authorizes_send(self):
        source=snapshots.save_snapshot(self.root,"Main",self.data)
        dest=self.root/"export"
        portable.export(source,dest)
        same=portable.TargetCapabilities(
            firmware_identity="FM-1_816",
            firmware_sha256=plan.FWSC_SHA256,
            drum_codec="g711-ulaw",
            physical_key_to_voice=tuple(drums.KEY_TO_VOICE),
            rates_hz=tuple(drums.RATES),
            capacities_bytes=tuple(drums.CAPACITY),
            abcs_bytes=76800,synth_format="BK11+BBS1",
            transport_abi="BBOY-FM816-EXACT-PAD-0x05",
        )
        readiness=portable.plan_portable_target(dest,same)
        self.assertEqual(readiness["action"],"READY_FOR_VERIFIED_FIRMWARE_ADAPTER")
        self.assertFalse(readiness["physical_transfer_authorized"])
        self.assertTrue(readiness["all_16_pads_mapped"])
        self.assertEqual(readiness["pads_needing_conversion"],[])
        self.assertEqual(readiness["pads_exceeding_target_capacity"],[])
        # Different target firmware can use same saved sounds, but may
        # require conversion, more storage or future physical adapter.
        migrated=portable.TargetCapabilities(
            firmware_identity="FM-1_900",
            firmware_sha256="a"*64,
            drum_codec="pcm16",
            physical_key_to_voice=tuple(range(16)),
            rates_hz=tuple([8000]*16),
            capacities_bytes=tuple([128]*16),
            abcs_bytes=24000,synth_format="BBOY-SYNTH-V2",
            transport_abi="BBOY-LOGICAL-PAD-V2",
        )
        assessment=portable.plan_portable_target(dest,migrated)
        self.assertEqual(assessment["target_firmware_identity"],"FM-1_900")
        self.assertEqual(assessment["action"],"NEEDS_CONVERSION_OR_REVIEW")
        self.assertTrue(assessment["pads_needing_conversion"])
        self.assertTrue(assessment["pads_exceeding_target_capacity"])
        self.assertFalse(assessment["abc_directly_compatible"])
        self.assertFalse(assessment["physical_transfer_authorized"])

    def test_ulaw_wav_expands_to_original_g711_pcm(self):
        import io,wave,struct
        u=bytes([0xff,0x7f,0x00,0x80,0x12,0x99])
        w=portable.wav_from_ulaw(u,16000)
        with wave.open(io.BytesIO(w),"rb") as reader:
            self.assertEqual(reader.getframerate(),16000)
            self.assertEqual(reader.getnchannels(),1)
            self.assertEqual(reader.getsampwidth(),2)
            self.assertEqual(reader.getnframes(),len(u))
            self.assertEqual(reader.readframes(len(u)),
                             portable.ulaw_to_pcm16(u))
        self.assertEqual(len(portable.ulaw_to_pcm16(u)),2*len(u))

if __name__=="__main__":
    unittest.main()
