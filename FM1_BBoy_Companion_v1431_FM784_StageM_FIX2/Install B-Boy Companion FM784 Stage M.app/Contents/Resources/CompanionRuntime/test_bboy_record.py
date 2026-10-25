import array
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from unittest import mock
import bboy_record as rec

class FakeStream:
 def __init__(self,**kwargs):
  self.kwargs=kwargs
 def __enter__(self):return self
 def __exit__(self,*args):return False
 def read(self,n):return ([[0.25,-0.5] for _ in range(n)],False)

class FakeSD:
 def query_devices(self):return [{'name':'Interface loopback','max_input_channels':2},{'name':'Output only','max_input_channels':0}]
 def InputStream(self,**kwargs):return FakeStream(**kwargs)

class TestRecord(unittest.TestCase):
 def test_record_channel_2(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'clip.wav'
   with mock.patch.object(rec,'_sounddevice',return_value=FakeSD()):
    data=rec.record(p,0,1,0.08,threading.Event())
   self.assertEqual(data['channel'],2)
   with wave.open(str(p),'rb') as w:
    self.assertEqual((w.getnchannels(),w.getframerate(),w.getsampwidth()),(1,44100,2))
    self.assertGreater(w.getnframes(),2000)
    self.assertLess(array.array('h',w.readframes(1))[0],0)
 def test_invalid_channel_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   with mock.patch.object(rec,'_sounddevice',return_value=FakeSD()):
    with self.assertRaisesRegex(ValueError,'Channel'):rec.record(Path(d)/'bad.wav',0,3,5,threading.Event())
 def test_bad_duration_rejected(self):
  with mock.patch.object(rec,'_sounddevice',return_value=FakeSD()):
   with self.assertRaisesRegex(ValueError,'1..60'):rec.record(Path('unused'),0,0,61,threading.Event())

if __name__=='__main__':unittest.main()

class FakeStereoFourChannelStream(FakeStream):
 def read(self,n):
  # Channels 1/2 are intentionally unrelated to the stereo loopback on 3/4.
  return ([[0.75,-0.25,0.6,-0.2] for _ in range(n)],False)

class FakeStereoFourChannelSD:
 def __init__(self):self.last_request=None
 def query_devices(self):return [{'name':'EVO4 - 4 inputs','max_input_channels':4}]
 def InputStream(self,**kwargs):
  self.last_request=kwargs
  return FakeStereoFourChannelStream(**kwargs)

class TestStereoToMono(unittest.TestCase):
 def test_channels_3_and_4_average_not_1_and_2(self):
  sd=FakeStereoFourChannelSD()
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'stereo.wav'
   with mock.patch.object(rec,'_sounddevice',return_value=sd):
    result=rec.record(p,0,(2,3),0.08,threading.Event())
   self.assertEqual(result['channel'],[3,4])
   self.assertEqual(result['mix'],'stereo-to-mono average')
   self.assertEqual(sd.last_request['channels'],4)
   self.assertEqual(sd.last_request['dtype'],'float32')
   with wave.open(str(p),'rb') as w:
    self.assertEqual((w.getnchannels(),w.getsampwidth(),w.getframerate()),(1,2,44100))
    value=array.array('h',w.readframes(1))[0]
    self.assertAlmostEqual(value,6553,delta=2) # (0.6-0.2)/2 * 32767

 def test_average_keeps_headroom_no_six_db_gain(self):
  class SameSidesSD(FakeStereoFourChannelSD):
   def InputStream(self,**kwargs):
    self.last_request=kwargs
    class SameSidesStream(FakeStream):
     def read(self,n):return ([[0.0,0.0,0.8,0.8] for _ in range(n)],False)
    return SameSidesStream(**kwargs)
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'loud.wav'
   with mock.patch.object(rec,'_sounddevice',return_value=SameSidesSD()):
    rec.record(p,0,(2,3),0.08,threading.Event())
   with wave.open(str(p),'rb') as w:
    value=array.array('h',w.readframes(1))[0]
    self.assertAlmostEqual(value,26214,delta=2) # 0.8, not clipped 1.6

 def test_stereo_pair_1_2_on_two_channel_virtual_device(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'virtual.wav'
   with mock.patch.object(rec,'_sounddevice',return_value=FakeSD()):
    info=rec.record(p,0,(0,1),0.08,threading.Event())
   self.assertEqual(info['channel'],[1,2])
   with wave.open(str(p),'rb') as w:
    self.assertAlmostEqual(array.array('h',w.readframes(1))[0],-4096,delta=2)

 def test_3_4_requires_four_input_channels(self):
  with tempfile.TemporaryDirectory() as d:
   with mock.patch.object(rec,'_sounddevice',return_value=FakeSD()):
    with self.assertRaisesRegex(ValueError,'Channel not available'):
     rec.record(Path(d)/'bad.wav',0,(2,3),0.08,threading.Event())

 def test_invalid_pair_or_non_pair_fails(self):
  for bad in [(2,2),(-1,3),(0,4),'3+4',(0,1,2),True]:
   with self.subTest(bad=bad):
    with self.assertRaises(ValueError):rec.resolve_channels(bad,4)

 def test_single_channel_four_still_supported(self):
  sd=FakeStereoFourChannelSD()
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'four.wav'
   with mock.patch.object(rec,'_sounddevice',return_value=sd):
    info=rec.record(p,0,3,0.08,threading.Event())
   self.assertEqual(info['channel'],4)
   with wave.open(str(p),'rb') as w:
    self.assertAlmostEqual(array.array('h',w.readframes(1))[0],-6553,delta=2)

