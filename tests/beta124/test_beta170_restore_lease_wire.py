"""B170 review-only Companion USB06 wire codec interoperability tests.

Never connects, opens MIDI ports, flashes, or bypasses current FM821.
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest
import zlib

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion")]
import bboy_beta170_restore_lease_wire as w

class FM821B170WireCodec(unittest.TestCase):
    def setUp(self):
        self.rows=(
            w.ItemSpec(w.SERVICE03,0,0x29,0x12345678,0x12345678),
            w.ItemSpec(w.SERVICE04,0,0x31,0x87654321,0x87654321),
            w.ItemSpec(w.SERVICE05,2,0x21,0xabcdef01,0xfedcba12),
            w.ItemSpec(w.SERVICE05,3,0x21,0xfedcba12,0x55667788),
        )

    def test_same_twenty_item_capacity_and_exact_C_manifest_record_layout(self):
        m=w.manifest(self.rows)
        self.assertEqual(m["count"],4)
        self.assertEqual(len(m["sha256"]),64)
        self.assertEqual(len(m["rows"]),4)
        self.assertTrue(all(len(x)==12 for x in m["rows"]))
        self.assertEqual(m["rows"][0][:4],bytes((3,0,0x29,0)))
        self.assertEqual(m["rows"][2][-8:],
                         bytes.fromhex("01efcdab12badcfe"))
        self.assertEqual(m["crc32"],zlib.crc32(b"".join(m["rows"]))&0xffffffff)

    def test_START_and_ITEM_all_packets_valid_7bit_SysEx(self):
        frames=w.plan_packets(self.rows,171)
        self.assertEqual(len(frames),5)
        for p in frames:
            self.assertEqual(p[:4],w.PFX)
            self.assertTrue(all(x<128 for x in p))
            self.assertEqual(sum(p)&127,127)
            self.assertEqual(len(p),12+2*p[10])
            self.assertEqual(p[8:10],b"\x00\x00")
            self.assertEqual(p[5:7],bytes((171&127,171>>7)))
        self.assertEqual(frames[0][4],w.START)
        self.assertEqual(frames[0][7],4)
        self.assertEqual(frames[0][10],4)
        self.assertEqual([x[4] for x in frames[1:]], [w.ITEM]*4)
        self.assertEqual([x[7] for x in frames[1:]], [0,1,2,3])

    def test_armed_packet_separate_from_untrusted_offline_plan(self):
        frames=w.plan_packets(self.rows,171)
        self.assertTrue(all(x[4]!=w.ARM for x in frames))
        arm=w.packet(w.ARM,171)
        self.assertEqual(arm[4],w.ARM)
        self.assertEqual(arm[10],0)
        nextframe=w.packet(w.NEXT,171,payload=(0x12345678).to_bytes(4,"little"))
        self.assertEqual(nextframe[4],w.NEXT)
        self.assertEqual(nextframe[10],4)

    def test_REPLY_status_phase_index_count_crosscheck(self):
        body=bytearray(w.PFX+bytes((0x60,w.ARM,171&127,171>>7,2,1,4,w.ACCEPT)))
        body.append((127-sum(body)&127)&127)
        self.assertEqual(len(body),13)
        r=w.parse_reply(bytes(body),expected_op=w.ARM,expected_nonce=171)
        self.assertEqual((r.phase,r.index,r.count,r.status),(2,1,4,w.ACCEPT))
        r=w.parse_reply(b"\xf0"+bytes(body)+b"\xf7",
                        expected_op=w.ARM,expected_nonce=171)
        self.assertEqual(r.nonce,171)

    def test_REPLY_rejects_foreign_stale_corrupt_and_bad_status(self):
        body=bytearray(w.PFX+bytes((0x60,w.CAPS,5,0,2,0,2,w.OK)))
        body.append((127-sum(body)&127)&127)
        with self.assertRaisesRegex(w.Stop,"stale"):
            w.parse_reply(bytes(body),expected_op=w.CAPS,expected_nonce=6)
        with self.assertRaisesRegex(w.Stop,"foreign"):
            w.parse_reply(bytes(body[:-1])+b"\x00",expected_op=w.CAPS,
                          expected_nonce=5)
        with self.assertRaises(w.Stop):
            w.parse_reply(b"\xf0\x01\x02\xf7",expected_op=w.CAPS,expected_nonce=5)

    def test_FORBIDDEN_0x03_replace_anyway_and_duplicate_target(self):
        with self.assertRaisesRegex(w.Stop,"safe-ownership"):
            w.ItemSpec(3,0,0x2a,1,1).wire()
        with self.assertRaisesRegex(w.Stop,"duplicate"):
            w.manifest((self.rows[0],self.rows[0]))

    def test_FORBIDDEN_wrong_0x04_target_or_changed_crc(self):
        for x in (w.ItemSpec(4,1,0x31,1,1),
                  w.ItemSpec(4,0,0x31,1,2)):
            with self.assertRaisesRegex(w.Stop,"DX7"):
                x.wire()

    def test_FORBIDDEN_drum_crc_chain_skips_expected_old_bank(self):
        x=w.ItemSpec(5,3,0x21,0x77777777,0x66666666)
        with self.assertRaisesRegex(w.Stop,"preceding whole BBD1"):
            w.manifest(self.rows[:3]+(x,))

    def test_FORBIDDEN_out_of_order_and_max_20_items(self):
        with self.assertRaisesRegex(w.Stop,"ordered"):
            w.manifest((self.rows[2],self.rows[0]))
        with self.assertRaisesRegex(w.Stop,"twenty"):
            w.manifest(tuple([self.rows[0]]*21))

    def test_packet_rejects_false_approval_payload_or_INVALID_nonce(self):
        for fn in (
            lambda:w.packet(w.ARM,0),
            lambda:w.packet(w.ARM,1,payload=b"FAKE"),
            lambda:w.packet(w.ITEM,1,slot=20,payload=b"0"*12),
            lambda:w.packet(w.NEXT,1,payload=b""),
            lambda:w.packet(w.CAPS,1,slot=1),
        ):
            with self.assertRaises(w.Stop):
                fn()

    def test_uninstalled_current_FM821_cannot_be_enabled_by_host_config(self):
        self.assertTrue(w.current_fm821_requires_each_home_select(
            {"identity":"FM-1_821","device_lease":w.CAPABILITY,"already_authorised":True}))
        code=(ROOT/"companion/bboy_beta170_restore_lease_wire.py").read_text()
        for forbidden in ("mido.open_input(","mido.open_output(",
                          "M-UPGRADE(","ota_fwrite(","fl_erase(",
                          "usb_write(","send_firmware(","subprocess.run("):
            self.assertNotIn(forbidden,code)

if __name__=="__main__":
    unittest.main()
