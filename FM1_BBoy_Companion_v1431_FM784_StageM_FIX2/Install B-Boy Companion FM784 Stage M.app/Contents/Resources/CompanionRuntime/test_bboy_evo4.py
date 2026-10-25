import array
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from unittest import mock
import bboy_record as rec

class EvoStream:
 def __init__(self,**kw):self.kw=kw
 def __enter__(self):return self
 def __exit__(self,*_):return False
 def read(self,n):return ([[0.9,-0.8,0.25,0.15] for _ in range(n)],False)

class EvoSD:
 def __init__(self,sample48000=False):self.kw=None;self.sample48000=sample48000
 def query_devices(self):return [{'name':'Built-in Microphone','max_input_channels':1},{'name':'EVO 4','max_input_channels':4}]
 def check_input_settings(self,**kw):
  if self.sample48000 and kw['samplerate']==44100:raise ValueError('unsupported 44100')
 def InputStream(self,**kw):self.kw=kw;return EvoStream(**kw)

class TestEvo(unittest.TestCase):
 def test_evo4_preferred(self):
  self.assertEqual(rec.recommended_device_index([{'name':'Mac microphone','channels':1},{'name':'EVO 4','channels':4}]),1)
  self.assertEqual(rec.recommended_device_index([{'name':'Mac microphone','channels':1}]),0)
  self.assertEqual(rec.preferred_capture(4,'EVO 4'),(2,3))
  self.assertEqual(rec.preferred_capture(4,'Other interface'),0)
  self.assertEqual(rec.preferred_capture(2,'EVO 4'),0)
 def test_stereo_evo_and_live_meter(self):
  sd=EvoSD();reports=[]
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'evo.wav'
   with mock.patch.object(rec,'_sounddevice',return_value=sd):
    result=rec.record(p,1,(2,3),0.08,threading.Event(),lambda sec,over,pk:reports.append((sec,over,pk)))
   self.assertEqual(result['channel'],[3,4]);self.assertEqual(result['rate'],44100)
   self.assertEqual(sd.kw['channels'],4);self.assertTrue(reports)
   self.assertAlmostEqual(result['peak'],0.2,places=3)
   with wave.open(str(p),'rb') as w:
    self.assertEqual(w.getframerate(),44100)
    self.assertAlmostEqual(array.array('h',w.readframes(1))[0],6553,delta=3)
 def test_48k_fallback(self):
  sd=EvoSD(sample48000=True)
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'evo.wav'
   with mock.patch.object(rec,'_sounddevice',return_value=sd):
    result=rec.record(p,1,(2,3),0.08,threading.Event())
   self.assertEqual(result['rate'],48000)
   with wave.open(str(p),'rb') as w:self.assertEqual(w.getframerate(),48000)
if __name__=='__main__':unittest.main()
