import importlib.util
import pathlib
import unittest

PATH=pathlib.Path(__file__).resolve().parents[1]/"desktop/tools/bboy_beta697_probe.py"
spec=importlib.util.spec_from_file_location("bb697_host",PATH)
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def u32(v): return [(v>>(7*i))&127 for i in range(5)]
def message(items):
    d=list(items)
    return tuple(d+[(127-(sum(d)&127))&127])

class HostTests(unittest.TestCase):
    def test_exact_caps_request(self):
        self.assertEqual(probe.make_request(1,(12,34)),[125,66,66,1,1,12,34])
    def test_exact_probe_request(self):
        self.assertEqual(probe.make_request(2,(12,34),0),[125,66,66,1,2,12,34,0])
    def test_cannot_request_arbitrary_location(self):
        for x in (-1,3,0xE0000):
            with self.assertRaises(ValueError):probe.make_request(2,(1,2),x)
    def test_cannot_request_unknown_opcode(self):
        with self.assertRaises(ValueError):probe.make_request(3,(1,2))
    def test_caps_decode(self):
        n=(4,5)
        d=message(probe.CAPS_REPLY+n+(1,1,3,0)+tuple(u32(0x100000))+tuple(u32(230400))+tuple(u32(0x97000))+tuple(u32(0xED000))+tuple(u32(0)))
        self.assertEqual(len(d),37)
        self.assertEqual(probe.parse_caps(d,n)['vm_start'],0x97000)
    def test_caps_rejects_writes(self):
        n=(4,5)
        d=message(probe.CAPS_REPLY+n+(1,1,3,1)+tuple(u32(0x100000))+tuple(u32(230400))+tuple(u32(0x97000))+tuple(u32(0xED000))+tuple(u32(0)))
        with self.assertRaises(probe.ProtocolError):probe.parse_caps(d,n)
    def test_caps_checksum(self):
        n=(4,5)
        d=list(message(probe.CAPS_REPLY+n+(1,1,3,0)+tuple(u32(0x100000))+tuple(u32(230400))+tuple(u32(0x97000))+tuple(u32(0xED000))+tuple(u32(0))))
        d[-1]^=1
        with self.assertRaises(probe.ProtocolError):probe.parse_caps(d,n)
    def test_success_probe(self):
        n=(9,10)
        d=message(probe.PROBE_REPLY+n+(2,0,1,28,1)+tuple(u32(0x1234abcd)))
        self.assertEqual(len(d),18)
        self.assertEqual(probe.parse_probe(d,n,2)['fnv32'],0x1234abcd)
    def test_busy_probe(self):
        n=(9,10)
        d=message(probe.PROBE_REPLY+n+(1,2,1,0,0)+tuple(u32(0)))
        self.assertEqual(probe.parse_probe(d,n,1)['status'],2)
    def test_failed_probe_leak_rejected(self):
        n=(9,10)
        d=message(probe.PROBE_REPLY+n+(1,3,1,1,0)+tuple(u32(0)))
        with self.assertRaises(probe.ProtocolError):probe.parse_probe(d,n,1)
    def test_wrong_site(self):
        n=(9,10)
        d=message(probe.PROBE_REPLY+n+(1,0,1,32,0)+tuple(u32(0)))
        with self.assertRaises(probe.ProtocolError):probe.parse_probe(d,n,2)
    def test_invalid_nonce(self):
        with self.assertRaises(ValueError):probe.make_request(1,(128,0))
    def test_invalid_ff_zero(self):
        n=(9,10)
        d=message(probe.PROBE_REPLY+n+(0,0,1,32,1)+tuple(u32(0)))
        with self.assertRaises(probe.ProtocolError):probe.parse_probe(d,n,0)
    def test_checksum_7bit(self):
        self.assertTrue(probe.checksum_valid(message([125,66,66,1,65,2,3])))
        self.assertFalse(probe.checksum_valid([125,66,66,1,65,2,3,128]))
    def test_no_writes_in_host_source(self):
        s=PATH.read_text().lower()
        for bad in ('mido.message("sysex", data=[0x00, 0x59', 'erase4k(', 'flash_write(', 'ota_prog('):
            self.assertNotIn(bad,s)
    def test_unrelated_ports_blocked(self):
        class M:
            @staticmethod
            def get_input_names():return ['A keyboard']
            @staticmethod
            def get_output_names():return ['A keyboard']
        with self.assertRaises(probe.ProtocolError):probe.select_ports(M(),'A keyboard','A keyboard')

if __name__=='__main__':unittest.main()
