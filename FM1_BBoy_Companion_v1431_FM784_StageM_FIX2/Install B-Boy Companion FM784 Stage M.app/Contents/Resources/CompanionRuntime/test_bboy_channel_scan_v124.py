"""Offline regression checks of raw all-channel input scan. No audio devices needed."""
import math
import threading
import unittest
from unittest import mock
import bboy_record as rec

class MockStream:
    def __init__(self, channels=4, silent=False, overflow=False):
        self.channels=channels; self.silent=silent; self.overflow=overflow
        self.received=[]
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self,n):
        self.received.append(n)
        values=([0.0]*self.channels if self.silent else [0.0,-0.125,0.25,0.0][:self.channels])
        return ([list(values) for _ in range(n)], self.overflow)

class MockSd:
    def __init__(self, channels=4, **kw):
        self.channels=channels; self.stream=MockStream(channels,**kw);self.last_request=None
    def query_devices(self):
        return [{'name':'EVO 4','max_input_channels':self.channels}]
    def check_input_settings(self,**kw): pass
    def InputStream(self,**kw): self.last_request=kw; return self.stream

class TestChannelScan(unittest.TestCase):
    def test_scans_all_raw_channels_and_does_not_mix(self):
        sd=MockSd()
        with mock.patch.object(rec,'_sounddevice',return_value=sd):
            data=rec.scan_input_channels(0,.5)
        self.assertEqual(data['active_channels'],[2,3])
        self.assertEqual(data['channel_count'],4)
        self.assertEqual(data['frames'],22050)
        self.assertEqual(sd.last_request['channels'],4)
        self.assertEqual(sd.last_request['dtype'],'float32')
        self.assertAlmostEqual(data['channels'][2]['peak'],.25)
        self.assertAlmostEqual(data['channels'][1]['rms'],.125)
        self.assertIsNone(data['channels'][0]['peak_dbfs'])
        report=rec.format_channel_scan(data)
        self.assertIn('QuickTime',report)
        self.assertIn('ACTIVE CHANNELS: 2, 3',report)
        self.assertIn('01        -inf dBFS',report)

    def test_all_silent_not_claimed_definite_privacy(self):
        sd=MockSd(silent=True)
        with mock.patch.object(rec,'_sounddevice',return_value=sd):
            data=rec.scan_input_channels(0,.5)
        report=rec.format_channel_scan(data)
        self.assertFalse(data['active_channels'])
        self.assertIn('ALL INPUT CHANNELS APPEAR SILENT',report)
        self.assertIn('Companion/Python microphone authorisation',report)

    def test_overflow_measured(self):
        sd=MockSd(overflow=True)
        with mock.patch.object(rec,'_sounddevice',return_value=sd):
            data=rec.scan_input_channels(0,.5)
        self.assertGreater(data['overflows'],0)

    def test_fails_for_missing_device(self):
        with mock.patch.object(rec,'_sounddevice',return_value=MockSd()):
            with self.assertRaisesRegex(ValueError,'disappeared'):
                rec.scan_input_channels(1,.5)

    def test_rejects_out_of_bounds_duration_and_channel_count(self):
        with mock.patch.object(rec,'_sounddevice',return_value=MockSd()):
            for duration in (-1,0.2,20):
                with self.subTest(duration=duration),self.assertRaisesRegex(ValueError,'duration'):
                    rec.scan_input_channels(0,duration)
        with mock.patch.object(rec,'_sounddevice',return_value=MockSd(channels=65)):
            with self.assertRaisesRegex(ValueError,'channel count'):
                rec.scan_input_channels(0,.5)

    def test_progress_and_stop(self):
        sd=MockSd()
        stop=threading.Event()
        vals=[]
        def progress(t):
            vals.append(t)
            stop.set()
        with mock.patch.object(rec,'_sounddevice',return_value=sd):
            data=rec.scan_input_channels(0,5,stop=stop,progress=progress)
        self.assertEqual(data['frames'],1024)
        self.assertTrue(vals)

if __name__=='__main__': unittest.main()
