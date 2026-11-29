from pathlib import Path
import sys, unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta193_fast_restore as f

class Fast(unittest.TestCase):
    def test_crc_only_selected_changes(self):
        target={"samples":dict.fromkeys("ABC",bytes(76800)),
                "dx7_bass":bytes(8192),"drum_raw":bytes(229376)}
        bank={i:f.checksum(target["samples"]["A"]) for i in range(3)}
        bank[3]=f.checksum(target["dx7_bass"]);bank[0]^=1
        drums={i:f.checksum(bytes(4096)) for i in range(56)}
        self.assertEqual(f.compare(target,f.ORDER,bank,drums),
                         (("sample_A",),("sample_B","sample_C","dx7_bass","drums"),False))
        self.assertEqual(f.compare(target,("sample_B",),{1:bank[1]},{}),((),("sample_B",),False))
        self.assertEqual(f.compare(target,("sample_A",),{0:None},{}),(("sample_A",),(),False))
        drums[1]^=1
        self.assertTrue(f.compare(target,("drums",),{},drums)[2])
    def test_packed_single_bank_counts(self):
        calls=[]
        def exchange(rx,tx,mido,op,nonce,bank=0,index=0):
            calls.append((op,bank,index))
            return bytes(128) if op==f.packed.READ else b""
        with patch.object(f.packed,"exchange",side_effect=exchange):
            result=f.packed_read(None,None,None,0,lambda *a:None)
        self.assertEqual(len(result),76800)
        self.assertEqual(len(calls),603)
        self.assertEqual(sum(op==f.packed.READ for op,_,_ in calls),600)
    def test_old_bank_mismatch_stops_before_confirmation(self):
        a=f.ABC;w=Mock();m=Mock();m.open_input.return_value.__enter__=Mock(return_value=Mock())
        m.open_output.return_value.__enter__=Mock(return_value=Mock())
        m.open_input.return_value.__exit__=Mock(return_value=False)
        m.open_output.return_value.__exit__=Mock(return_value=False)
        u=Mock();u._mido.return_value=m
        confirm=Mock()
        with patch.object(a,"prepare",return_value=bytes(76800)),patch.object(a,"modules",return_value=(w,u)), \
             patch.object(f.old.ram,"trusted_ports"),patch.object(f.old.ram,"trusted_identity"), \
             patch.object(a,"_read",return_value=bytes(76800)),patch.object(a,"_exchange") as send, \
             patch.object(f,"packed_read",return_value=b"wrong"):
            with self.assertRaisesRegex(RuntimeError,"old sample reads differ"):
                f.write_sample("A",Path("source"),"port",f.checksum(bytes(76800)),Path("."),confirm,lambda *a:None)
        confirm.assert_not_called();send.assert_not_called()
if __name__=="__main__":unittest.main()
