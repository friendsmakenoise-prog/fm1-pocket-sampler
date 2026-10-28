import hashlib,importlib.util,pathlib,sys,unittest,tempfile,plistlib,zlib
from unittest.mock import patch
from dataclasses import dataclass
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'companion'))
import bboy_devicelink as link


def response(nonce,corrupt=False,overwrite=None):
    numbers=(0x100000,230400,0x97000,0xED000,0)
    buf=bytearray(link.PREFIX+bytes((0x41,nonce&127,nonce>>7,1,1,3,0)))
    for n in numbers:
        buf.extend((n>>(7*i))&127 for i in range(5))
    if overwrite:
        pos,val=overwrite;buf[pos]=val
    buf.append((127-(sum(buf)&127))&127)
    if corrupt:buf[16]^=1
    assert len(buf)==37
    return bytes(buf)

class Msg:
    def __init__(self,typ='sysex',data=b''):self.type=typ;self.data=data
class FakeRx:
    def __init__(self):self.pending=[]
    def iter_pending(self):
        p,self.pending=self.pending,[]
        return p
class FakeTx:
    def __init__(self,rx,nonce,reply=True,stale=False):self.rx=rx;self.nonce=nonce;self.sent=[];self.reply=reply;self.stale=stale
    def send(self,msg):
        self.sent.append(msg)
        if self.reply:
            if self.stale:self.rx.pending.append(Msg(data=response(self.nonce^0x7f)))
            self.rx.pending.append(Msg(data=response(self.nonce)))
class FakeMido:
    @staticmethod
    def Message(typ,data):return Msg(typ,bytes(data))

class Contract(unittest.TestCase):
    def test_exact_request(self):
        self.assertEqual(link.request_caps(258),b'\x7dBB\x01\x01\x02\x02')
        for nonce in (-1,16384,1.0,True):
            with self.assertRaises(ValueError):link.request_caps(nonce)
    def test_strict_parse_and_known_capacity(self):
        cap=link.parse_caps(response(756),756)
        self.assertEqual((cap.sample_bytes,cap.slots,cap.sample_seconds),(230400,3,16.0))
        self.assertFalse(cap.sample_upload_enabled)
        self.assertIn('hot-swap: LOCKED',cap.report())
    def test_stale_corrupt_short_and_foreign_rejected(self):
        r=response(501)
        for raw,nonce in ((r,502),(r[:-1],501),(response(501,True),501),
                          (b'\x7dBB\x02'+r[4:],501),(r[:-1]+b'\xff',501)):
            with self.assertRaises(ValueError):link.parse_caps(raw,nonce)
        with self.assertRaises(ValueError):link.parse_caps(r,501,identity='FM-1_785')
    def test_unexpected_write_claim_refused(self):
        for changed in ((10,1),(7,0),(8,2),(9,4),(31,1),(16,3)):
            with self.assertRaises(ValueError):link.parse_caps(response(5,overwrite=changed),5)
    def test_midi_exchange_sends_one_readonly_request(self):
        rx=FakeRx();tx=FakeTx(rx,201,stale=True)
        result=link.exchange_caps(rx,tx,FakeMido,201,timeout=.3)
        self.assertEqual(result.identity,'FM-1_790')
        self.assertEqual([bytes(x.data) for x in tx.sent],[link.request_caps(201)])
    def test_midi_no_response_timeout(self):
        rx=FakeRx();tx=FakeTx(rx,201,reply=False)
        with self.assertRaises(TimeoutError):link.exchange_caps(rx,tx,FakeMido,201,timeout=.3)
        self.assertEqual(len(tx.sent),1)
    def test_main_crate_pinned_sha(self):
        import bboy_assetproto as proto
        self.assertEqual(proto.PREFIX[-1],2)
        with self.assertRaises(RuntimeError):proto.assert_firmware_support('FM-1_790',True)
        # The source patch must only affect GUI navigation, not project transfer.
        p=ROOT/'scripts/install-companion-crate-link-v1435.py'
        spec=importlib.util.spec_from_file_location('link_install',p)
        installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
        self.assertEqual(installer.EXPECTED['bboy_companion.py'],'59ffe0f61cb14bcf4c2fca334a8d2b548084391c64918bd37374d1d1cf48e8fc')
        self.assertEqual(installer.EXPECTED['bboy_crate.py'],'4d227581a206050ccd4eaf44822b94ffcf06326113292c0a2751e782c6eb09f5')
        original=zlib.decompress((ROOT/'tests/stageAA/fixtures/v1434_companion_main.py.zlib').read_bytes()).decode('utf8')
        self.assertEqual(hashlib.sha256(original.encode()).hexdigest(),installer.EXPECTED['bboy_companion.py'])
        patched=installer.patch_main(original)
        self.assertIn('self.crate.attach_ports',patched)
        self.assertIn('Companion 0.14.35',patched)
        import bboy_crate
        self.assertTrue(callable(bboy_crate.CrateHome))
    def test_offline_install_preserves_existing_app(self):
        # Mock .app using exact pinned Stage Z source and minimal Info.plist.
        spec=importlib.util.spec_from_file_location('aa_installer',ROOT/'scripts/install-companion-crate-link-v1435.py')
        installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
        txt=zlib.decompress((ROOT/'tests/stageAA/fixtures/v1434_companion_main.py.zlib').read_bytes()).decode('utf8')
        with tempfile.TemporaryDirectory() as td:
            tmp=pathlib.Path(td)
            src=tmp/'Crate v14.34.app';rt=src/'Contents/Resources/CompanionRuntime'
            rt.mkdir(parents=True)
            (rt/'bboy_companion.py').write_text(txt)
            for fn in ('bboy_crate.py','bboy_assetproto.py','bboy_usb.py'):
                (rt/fn).write_bytes((ROOT/'tests/stageAA/fixtures'/fn).read_bytes())
            with (src/'Contents/Info.plist').open('wb') as f:
                plistlib.dump({'CFBundleIdentifier':'org.example.bboycrate'},f)
            changed=installer.prepare(src)
            self.assertIn('bboy_devicelink.py',changed)
            original=hashlib.sha256((rt/'bboy_companion.py').read_bytes()).hexdigest()
            installer.DEST=tmp/'Companion 0.14.35.app'
            installer.install(src,changed)
            self.assertEqual(hashlib.sha256((rt/'bboy_companion.py').read_bytes()).hexdigest(),original)
            self.assertTrue((installer.DEST/'Contents/Resources/CompanionRuntime/bboy_devicelink.py').is_file())
            new_main=(installer.DEST/'Contents/Resources/CompanionRuntime/bboy_companion.py').read_text()
            self.assertIn('self.crate.attach_ports',new_main)
            self.assertEqual(plistlib.loads((installer.DEST/'Contents/Info.plist').read_bytes())['CFBundleDisplayName'],
                             'B-Boy Companion Crate Link FM790')

    def test_separate_namespace_and_no_transport_writer(self):
        txt=(ROOT/'companion/bboy_devicelink.py').read_text()
        self.assertNotIn('OP_BEGIN',txt)
        self.assertNotIn('ota_prog(',txt)
        self.assertNotIn('ota_erase(',txt)
        self.assertNotIn('OP_ACTIVATE',txt)
        self.assertNotIn('open_output(',txt.replace('mido.open_output(',''))
        self.assertEqual(link.PREFIX,b'\x7dBB\x01')
    def test_gui_smoke(self):
        import tkinter as tk
        from tkinter import ttk
        import bboy_crate
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No display available')
        try:
            root.withdraw();tab=ttk.Notebook(root)
            status=tk.StringVar(value='ready');dest=tk.StringVar(value='/tmp');slot=tk.StringVar(value='A')
            dummy=ttk.Frame(tab);tab.add(dummy,text='Sample')
            crate=bboy_crate.CrateHome(tab,root,{'sample':dummy},dest,slot,status)
            self.assertIn('CHECK LIVE USB LINK',crate.link_button.cget('text'))
            self.assertFalse(crate._link_running)
            crate.check_live_link()  # no ports attached: MUST NOT open MIDI
            self.assertIn('NOT CONNECTED',crate.link_status.get())
            root.update()
        finally:root.destroy()

if __name__=='__main__':unittest.main(verbosity=2)
