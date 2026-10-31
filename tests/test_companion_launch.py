import importlib.util, pathlib, tempfile,plistlib,stat,unittest
from unittest.mock import patch
p=pathlib.Path(__file__).resolve().parents[1]/'scripts'/'check-companion-fm805-launch.py'
s=importlib.util.spec_from_file_location('stagebi_launch',p)
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)

class LaunchTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); root=pathlib.Path(self.tmp.name)
  self.app=root/m.EXPECTED_NAME
  (self.app/'Contents'/'MacOS').mkdir(parents=True)
  with (self.app/'Contents'/'Info.plist').open('wb') as f:
   plistlib.dump({'CFBundleIdentifier':'org.bboy.app.provisioner1442','CFBundleExecutable':'B-BoyLauncher'},f)
  self.executable=self.app/'Contents'/'MacOS'/'B-BoyLauncher'
  self.executable.write_text('#!/bin/sh\nexit 0\n')
 def tearDown(self):self.tmp.cleanup()
 def test_repair_only_launcher_execute_bit(self):
  self.executable.chmod(0o644)
  with patch.object(m,'call',side_effect=lambda cmd,timeout=25: {'exit':0,'stdout':'','stderr':''}) as fake:
   output,code=m.run(self.app,repair=True)
  self.assertEqual(code,0)
  self.assertTrue(output['changed'])
  self.assertEqual(stat.S_IMODE(self.executable.stat().st_mode),0o744)
  self.assertTrue(any(c.args[0][:3]==['codesign','--force','--deep'] for c in fake.call_args_list))
 def test_valid_launcher_not_modified(self):
  self.executable.chmod(0o755)
  with patch.object(m,'call',side_effect=lambda cmd,timeout=25: {'exit':0,'stdout':'','stderr':''}) as fake:
   output,code=m.run(self.app,repair=True)
  self.assertEqual(code,0)
  self.assertFalse(output['changed'])
  self.assertEqual(stat.S_IMODE(self.executable.stat().st_mode),0o755)
  self.assertFalse(any('--force' in c.args[0] for c in fake.call_args_list))
 def test_signing_failure_is_not_reported_as_success(self):
  self.executable.chmod(0o644)
  def cmd(argv,timeout=25):return {'exit':1 if '--force' in argv else 0,'stdout':'','stderr':'synthetic signing error'}
  with patch.object(m,'call',side_effect=cmd): output,code=m.run(self.app,repair=True)
  self.assertEqual(code,2)
  self.assertIn('signing failed',output['result'])
 def test_inspect_missing_executable(self):
  self.executable.chmod(0o644)
  _,d=m.inspect(self.app)
  self.assertFalse(d['owner_executable'])
 def test_inspect_executable(self):
  self.executable.chmod(0o755)
  _,d=m.inspect(self.app)
  self.assertTrue(d['owner_executable'])
 def test_reject_wrong_bundle_id(self):
  with (self.app/'Contents'/'Info.plist').open('wb') as f:
   plistlib.dump({'CFBundleIdentifier':'org.bboy.another','CFBundleExecutable':'B-BoyLauncher'},f)
  with self.assertRaisesRegex(ValueError,'unrecognised bundle'):m.inspect(self.app)
 def test_reject_outside_app_name(self):
  with self.assertRaises(ValueError):m.inspect(self.app.with_name('Old Companion.app'))
 def test_reject_invalid_executable(self):
  with (self.app/'Contents'/'Info.plist').open('wb') as f:
   plistlib.dump({'CFBundleIdentifier':'org.bboy.app.provisioner1442','CFBundleExecutable':'../../bad'},f)
  with self.assertRaisesRegex(ValueError,'CFBundleExecutable'):m.inspect(self.app)
 def test_reject_symlink(self):
  self.executable.unlink();self.executable.symlink_to('/bin/sh')
  with self.assertRaisesRegex(ValueError,'missing/not a regular'):m.inspect(self.app)

if __name__=='__main__':unittest.main()
