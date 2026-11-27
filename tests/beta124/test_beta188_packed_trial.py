"""B188 physical boundary tests with injected transport, no connected hardware."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import beta188_fm822_packed_trial as t
class Trial(unittest.TestCase):
    def test_wrong_identity_stops_before_midi(self):
        ports=SimpleNamespace(inputs=("in",),outputs=("out",))
        with patch.object(t.usb,"list_ports",return_value=ports), \
             patch.object(t.usb,"probe_identity",return_value="FM-1_821"), \
             patch.object(t.usb,"_mido") as m:
            with self.assertRaisesRegex(RuntimeError,"not FM822"):
                t.trial("in","out",{})
            m.assert_not_called()
    def test_read_only_allowlist(self):
        tx=Mock();gate=t.ReadOnlyTx(tx)
        packets=(t.packed.packet(t.packed.CAPS,7),t.packed.packet(t.packed.READ,7,0,599),
                 t.drum.packet(t.drum.READ,7,55,31),t.checksums.packet(t.checksums.BANK_CRC,7,3))
        for raw in packets:gate.send(SimpleNamespace(type="sysex",data=raw))
        self.assertEqual(gate.count,4)
        for raw in (b"\x7d\x42\x42\x03"+packets[0][4:],
                    packets[0][:4]+b"\x23"+packets[0][5:],
                    packets[0][:-1]+bytes((packets[0][-1]^1,))):
            with self.assertRaises((ValueError,RuntimeError)):
                gate.send(SimpleNamespace(type="sysex",data=raw))
        self.assertEqual(tx.send.call_count,4)
    def test_component_match(self):
        ref={"samples":{"A":b"a","B":b"b","C":b"c"},"dx7_bass":b"x","drum_raw":b"r","drums":b"d"}
        self.assertTrue(all(t.compare_exact(ref,ref).values()))
        self.assertFalse(t.compare_exact(dict(ref,samples=dict(ref["samples"],A=b"z")),ref)["sample_A"])
if __name__=="__main__":unittest.main()
