"""FM816 Beta1.3.0 Complete Profile Restore — host/USB-sender safety regression.

Full synthetic FWSC and physical BN25 drum bank; NO real hardware writes.
Proves selective A/B/C+DX7+drum restoration, strict preflight, immutable
profile source, new real previous-state backup before writes, exact
same-firmware CRC-neutral drum sequence, physical per-pad receipt checks,
fail-closed partial restore, and full Companion clone preserve.
"""
from __future__ import annotations
from pathlib import Path
import json
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import bboy_beta130_restore_profile as restore
import bboy_beta129_profiles as profiles
import bboy_beta127_workflow as workflow
import bboy_beta126_drum_wire as wire
import bboy_beta126_drum_plan as planner
import bboy_beta124_drum_bank as drums
import bboy_beta130_fm816_sample_restore as sample816
import bboy_beta130_fm816_dx7_restore as dx816
import install_beta130_restore_profiles_companion as installer
import stageaz_fwsc as fw
import test_beta126_fm816_writer as writer_fixture

class RestoreProfile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        writer_fixture.FM816WriterParity.setUpClass()
        cls.fx=writer_fixture.FM816WriterParity
        cls.kit1=cls.fx.fx.kit.replace_key(2,b"\xB5"*950,"SNARE CUSTOM")
        cls.first=wire.build_transition(cls.fx.plain,cls.kit1,2)
        stage=cls.fx.plain[:wire.BASE]+cls.first.new_bank+cls.fx.plain[wire.END:]
        cls.kit2=cls.kit1.replace_key(9,b"\xC2"*1050,"SUB CUSTOM")
        cls.second=wire.build_transition(stage,cls.kit2,9)
        cls.target_bank=cls.second.new_bank
        cls.target_plain=cls.fx.plain[:wire.BASE]+cls.target_bank+cls.fx.plain[wire.END:]
        cls.target_raw=fw.encrypt_flash(cls.target_plain)[wire.BASE:wire.END]
        cls.current_raw=fw.encrypt_flash(cls.fx.plain)[wire.BASE:wire.END]

    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root=Path(self.dir.name)
        self.fwsc=self.root/"synthetic_FM816.fwsc"
        self.live={
            "firmware_identity":"FM-1_816",
            "samples":{"A":b"\x51"*76800,"B":b"\x52"*76800,"C":b"\x53"*76800},
            "dx7_bass":b"\x54"*8192,
            "drum_raw":self.current_raw,"drums":self.fx.bank,
        }
        self.target={
            "firmware_identity":"FM-1_816",
            "samples":{"A":b"\x61"*76800,"B":b"\x52"*76800,"C":b"\x53"*76800},
            "dx7_bass":b"\x64"*8192,
            "drum_raw":self.target_raw,"drums":self.target_bank,
        }
        # Production bass inspect remains strict; fixture's constructed
        # shared bank bytes are mock test data, not real BK11+BBS1.
        a=patch.object(profiles.bass,"inspect_bank",return_value={
            "bass_voices":10,"dx7_voices":50})
        b=patch.object(planner,"FWSC_SHA256",wire.sha(self.fx.candidate))
        c=patch.object(planner,"KICK_BBD1_SHA256",wire.sha(self.fx.bank))
        d=patch.object(workflow,"FIRMWARE_CANDIDATES",(self.fwsc,))
        for item in (a,b,c,d):
            item.start();self.addCleanup(item.stop)
        self.snapshot=profiles.save_snapshot(self.root,"Main",self.target)
        # Firmware test fixture is created AFTER initialisation of the
        # intentionally blank B-BOY profile library.
        self.fwsc.write_bytes(self.fx.candidate)
        self.baseline={p.name:p.read_bytes()
            for p in self.snapshot.iterdir() if p.is_file()}

    def test_live_capture_pinned_all_drum_changes_and_unselected_banks(self):
        with patch.object(restore.profiles,"read_connected",
                          return_value=self.live) as physical:
            plan=restore.preview_connected(self.snapshot,"Felucca")
        physical.assert_called_once()
        self.assertEqual(plan.port,"Felucca")
        self.assertEqual(plan.changed_abc,("A",))
        self.assertTrue(plan.change_dx7)
        self.assertEqual(plan.drum_keys,(2,9))
        self.assertEqual(plan.describe()["planned_operations"],4)
        self.assertEqual(plan.drum_plans[0].old_bank,self.fx.bank)
        self.assertEqual(plan.drum_plans[1].old_bank,plan.drum_plans[0].new_bank)
        self.assertEqual([s.index for s in plan.drum_plans[0].modified[-2:]],[0,1])
        self.assertTrue(all(wire.allowed(step.key,s.index)
                    for step in plan.drum_plans for s in step.modified))
        final=workflow.kit_from_bank(plan.drum_plans[-1].new_bank)
        self.assertEqual(final.samples,self.kit2.samples)
        self.assertEqual(final.names,self.kit2.names)
        self.assertFalse(plan.describe()["device_modified"])
        self.assertEqual(
            {p.name:p.read_bytes() for p in self.snapshot.iterdir() if p.is_file()},
            self.baseline)

    def test_execute_saves_complete_previous_banks_before_any_write(self):
        plan=restore.prepare_from_capture(self.snapshot,"Felucca",self.live)
        calls=[]; confirmed=[]
        def confirm():
            confirmed.append(len(calls))
        def sample(slot,source,port,choice,typed,**kwargs):
            calls.append(("Sample",slot))
            self.assertEqual(slot,"A")
            self.assertEqual(choice,"backup-replace")
            self.assertEqual(typed,"BACK UP AND REPLACE A")
            pre=self.root/"profiles"/restore.BEFORE_RESTORE_PROFILE/"snapshots"
            self.assertTrue(pre.is_dir() and len(list(pre.iterdir()))==1)
            kwargs["begin_confirm"]()
            return {"slot":slot,"sha256":wire.sha(source.read_bytes()),
                    "readback_verified":True}
        def dx7(source,port,typed,**kwargs):
            calls.append(("DX7",))
            self.assertEqual(typed,"REPLACE DX7 BANK")
            kwargs["confirm"]()
            return {"result":"DX7_BANK_BYTE_EXACT_VERIFIED",
                    "firmware":"FM-1_816",
                    "sha256":wire.sha(source.read_bytes())}
        def drum(step,port,typed,**kwargs):
            calls.append(("Drum",step.key))
            self.assertEqual(kwargs["source_reads"],2)
            kwargs["confirm"]()
            return self.root/"dummy-receipt",{
                    "firmware_identity":"FM-1_816",
                    "physical_key":step.key,
                    "new_bbd1_sha256":wire.sha(step.new_bank),
                    "all_changed_raw_sectors_readback_verified":True}
        result=restore.execute(plan,restore.PHRASE,confirm=confirm,
             sample_sender=sample,dx_sender=dx7,drum_sender=drum)
        self.assertEqual(calls,[("Sample","A"),("DX7",),("Drum",2),("Drum",9)])
        self.assertEqual(len(confirmed),4)
        self.assertEqual(result["completed_count"],4)
        self.assertTrue(result["reboot_required"])
        before=Path(result["before_restore_backup"])
        self.assertEqual(
            profiles.verify_snapshot(before)["profile"],
            restore.BEFORE_RESTORE_PROFILE)
        self.assertEqual((before/"A.ulaw").read_bytes(),self.live["samples"]["A"])
        self.assertEqual((before/"drums.bbd1").read_bytes(),self.live["drums"])
        self.assertEqual(
            {p.name:p.read_bytes() for p in self.snapshot.iterdir() if p.is_file()},
            self.baseline)

    def test_staged_source_is_pinned_to_profile_digest_not_original_path(self):
        source=self.snapshot/"A.ulaw"
        correct=source.read_bytes()
        expected=wire.sha(correct)
        with restore._staged_verified_source(
                self.snapshot,"A.ulaw",expected,self.root) as staging:
            self.assertNotEqual(staging,source)
            self.assertEqual(staging.read_bytes(),correct)
            source.write_bytes(b"\xEE"*76800)
            # Changes to the user profile after stage creation cannot
            # silently change the bytes handed to the sender.
            self.assertEqual(staging.read_bytes(),correct)
        self.assertFalse(staging.exists())
        with self.assertRaisesRegex(restore.Stop,"source changed"):
            with restore._staged_verified_source(
                    self.snapshot,"A.ulaw",expected,self.root):
                self.fail("digest mismatch must stop before physical BEGIN")
        source.write_bytes(correct)
        self.assertTrue(profiles.verify_snapshot(
            self.snapshot)["full_four_bank_archive_ready"])

    def test_partial_stop_reports_completed_and_original_snapshot_retained(self):
        plan=restore.prepare_from_capture(self.snapshot,"Felucca",self.live)
        calls=[]
        def sample(slot,source,port,choice,typed,**kwargs):
            calls.append("A")
            return {"slot":"A","sha256":wire.sha(source.read_bytes()),
                    "readback_verified":True}
        def dx7(*args,**kwargs):
            calls.append("DX7")
            raise RuntimeError("simulated physical NOR abort")
        def drum(*args,**kwargs):
            calls.append("DRUM")
            raise AssertionError("must never continue after stopped bank")
        with self.assertRaisesRegex(restore.Stop,"PARTIAL RESTORE STOPPED.*Sample A"):
            restore.execute(plan,restore.PHRASE,
                confirm=lambda:None,
                sample_sender=sample,dx_sender=dx7,drum_sender=drum)
        self.assertEqual(calls,["A","DX7"])
        self.assertEqual(len(list((self.root/"profiles"/"Before Restore"/"snapshots").iterdir())),1)
        self.assertTrue(profiles.verify_snapshot(self.snapshot)["full_four_bank_archive_ready"])

    def test_all_identical_no_write_or_before_restore_backup(self):
        target=dict(self.target)
        plan=restore.prepare_from_capture(self.snapshot,"Felucca",target)
        self.assertFalse(plan.has_changes)
        self.assertEqual(plan.drum_keys,())
        self.assertEqual(plan.changed_abc,())
        self.assertFalse(plan.change_dx7)
        def wrong(*args,**kwargs):raise AssertionError("device writer should not run")
        result=restore.execute(plan,restore.PHRASE,
             confirm=lambda:None,sample_sender=wrong,
             dx_sender=wrong,drum_sender=wrong)
        self.assertEqual(result["result"],"ALREADY_MATCHES")
        self.assertFalse((self.root/"profiles"/"Before Restore").exists())

    def test_all_bank_restore_fail_closed_on_identity_or_damaged_source(self):
        bad=dict(self.live,firmware_identity="FM-1_813")
        with self.assertRaisesRegex(Exception,"wrong actual|not exact FM816"):
            restore.prepare_from_capture(self.snapshot,"Felucca",bad)
        p=self.snapshot/"A.ulaw"
        p.write_bytes(b"\0"*76800)
        with self.assertRaisesRegex(Exception,"damaged"):
            restore.prepare_from_capture(self.snapshot,"Felucca",self.live)
        self.assertFalse((self.root/"profiles"/"Before Restore").exists())

    def test_missing_or_wrong_fwsc_refuses_drums_before_any_write(self):
        with patch.object(workflow,"FIRMWARE_CANDIDATES",()):
            with self.assertRaisesRegex(workflow.Stop,"verified FM816 firmware not found"):
                restore.prepare_from_capture(self.snapshot,"Felucca",self.live)
        other=self.root/"unknown.fwsc"
        other.write_bytes(b"not pinned")
        with self.assertRaisesRegex(planner.Stop,"exact independently audited"):
            restore.prepare_from_capture(self.snapshot,"Felucca",self.live,firmware=other)

    def test_name_only_drum_change_is_refused_before_any_write(self):
        # A metadata-only difference cannot be expressed by the existing
        # guarded one-pad writer; NEVER produce an audio-changing kludge.
        same_audio=self.kit2
        voice=drums.KEY_TO_VOICE[1]  # physical pad 02
        changed_live_kit=same_audio.replace_voice(
            voice,same_audio.samples[voice],"OTHER LABEL")
        with patch.object(restore.profiles,"validate_snapshot",
                          return_value=changed_live_kit):
            with self.assertRaisesRegex(restore.Stop,"LABEL ONLY"):
                restore.prepare_from_capture(
                    self.snapshot,"Felucca",self.target)
        self.assertFalse((self.root/"profiles"/"Before Restore").exists())

class GuardedSenders(unittest.TestCase):
    def test_fm816_forks_only_change_one_device_identity_literal(self):
        for prior,new,marker in (
            ("beta100_sample_swap.py","bboy_beta130_fm816_sample_restore.py",
             "IDENTITY='FM-1_811'"),
            ("beta110_dx7_swap.py","bboy_beta130_fm816_dx7_restore.py",
             "IDENTITY = 'FM-1_811'"),
        ):
            a=(ROOT/"companion"/prior).read_text()
            b=(ROOT/"companion"/new).read_text()
            self.assertEqual(a.count(marker),1)
            self.assertEqual(b,a.replace(
                marker,marker.replace("FM-1_811","FM-1_816")))
        self.assertEqual(sample816.IDENTITY,"FM-1_816")
        self.assertEqual(dx816.IDENTITY,"FM-1_816")
        # Neither writer loses physical pre-write backup or readback.
        for new in ("bboy_beta130_fm816_sample_restore.py",
                    "bboy_beta130_fm816_dx7_restore.py"):
            data=(ROOT/"companion"/new).read_text()
            self.assertIn("_save_backup(",data)
            self.assertIn("READ",data)
            self.assertIn("VERIFY",data)
            self.assertTrue("HOME+SELECT" in data or "HOME + SELECT" in data)

class FullAppClone(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.parent=self.root/"Full 1.2.9.2.app"
        self.target=self.root/"Full 1.3.0.app"
        self.rt=self.parent/"Contents/Resources/CompanionRuntime"
        self.rt.mkdir(parents=True)
        exe=self.parent/"Contents/MacOS"/"B-Boy"
        exe.parent.mkdir()
        exe.write_bytes(b"native full companion")
        meta={
             "CFBundleIdentifier":"com.bboy.test"+installer.previous.SUFFIX,
             "CFBundleName":installer.previous.DISPLAY,
             "CFBundleDisplayName":installer.previous.DISPLAY,
             "CFBundleExecutable":"B-Boy"}
        (self.parent/"Contents/Info.plist").write_bytes(plistlib.dumps(meta))
        (self.rt/installer.CRATE).write_text(
            "import bboy_beta129_backup_ui as recovery\n"
            "def make(root):\n"
            "    root.title('Companion 1.2.9.2')\n")
        for filename in installer.PARENTS:
            path=self.rt/filename
            if path.exists():continue
            if filename in ("beta100_sample_swap.py","beta110_dx7_swap.py"):
                path.write_bytes((ROOT/"companion"/filename).read_bytes())
            else:path.write_text("# unchanged original "+filename+"\n")
        self.baseline={p.name:p.read_bytes() for p in self.rt.iterdir()}

    def test_install_separate_app_keeps_all_original_writers_intact(self):
        a,b,meta,crate,mods=installer.inspect(self.parent,self.target)
        self.assertIn("Companion 1.3.0",crate)
        self.assertIn(installer.NEW,crate)
        with patch.object(installer.previous.prior.base,"codesign",return_value=None):
            installer.install(a,b,meta,crate,mods)
        self.assertTrue(installer.verify(a,b,meta,crate,mods))
        self.assertEqual(self.baseline,
            {p.name:p.read_bytes() for p in self.rt.iterdir()})
        self.assertIn(installer.NEW,
            (installer.runtime(b)/installer.CRATE).read_text())
        self.assertEqual((installer.runtime(b)/"beta126_drum_swap.py").read_bytes(),
                         self.baseline["beta126_drum_swap.py"])
        with self.assertRaisesRegex(installer.Stop,"already exists"):
            installer.install(a,b,meta,crate,mods)

    def test_older_installed_companion_writer_revisions_do_not_block_fork_audit(self):
        # Reproduce the owner-observed installer STOP: the previously
        # installed full app is not guaranteed to contain literal
        # IDENTITY='FM-1_811' in its historical client modules.
        # The new FM816 writers must instead be checked against the
        # exact separately reviewed repository reference, preserving
        # ANY previous app bytes without rewriting those clients.
        previous_sample=self.rt/"beta100_sample_swap.py"
        previous_dx7=self.rt/"beta110_dx7_swap.py"
        a=previous_sample.read_text()
        b=previous_dx7.read_text()
        self.assertEqual(a.count("IDENTITY='FM-1_811'"),1)
        self.assertEqual(b.count("IDENTITY = 'FM-1_811'"),1)
        previous_sample.write_text(
            a.replace("IDENTITY='FM-1_811'",'IDENTITY = "FM-1_816"'))
        previous_dx7.write_text(
            b.replace("IDENTITY = 'FM-1_811'",'IDENTITY = "FM-1_816"'))
        self.assertNotIn("IDENTITY='FM-1_811'",previous_sample.read_text())
        self.assertNotIn("IDENTITY = 'FM-1_811'",previous_dx7.read_text())
        retained={p.name:p.read_bytes() for p in self.rt.iterdir()}
        src,dst,meta,crate,modules=installer.inspect(self.parent,self.target)
        self.assertEqual(modules["bboy_beta130_fm816_sample_restore.py"],
                         (ROOT/"companion"/"bboy_beta130_fm816_sample_restore.py").read_text())
        self.assertEqual(modules["bboy_beta130_fm816_dx7_restore.py"],
                         (ROOT/"companion"/"bboy_beta130_fm816_dx7_restore.py").read_text())
        with patch.object(installer.previous.prior.base,"codesign",return_value=None):
            installer.install(src,dst,meta,crate,modules)
        self.assertTrue(installer.verify(src,dst,meta,crate,modules))
        self.assertEqual(retained,
                         {p.name:p.read_bytes() for p in self.rt.iterdir()})
        dest=installer.runtime(dst)
        for name in ("beta100_sample_swap.py","beta110_dx7_swap.py"):
            self.assertEqual((dest/name).read_bytes(),retained[name])
        self.assertFalse((self.target/"DOES_NOT_EXIST").exists())

    def test_guarded_repository_identity_only_fork_rejects_other_code_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            reference=root/"original.py"
            output=root/"fm816.py"
            original=(ROOT/"companion"/"beta100_sample_swap.py").read_text()
            reference.write_text(original)
            correct=(ROOT/"companion"/"bboy_beta130_fm816_sample_restore.py").read_text()
            output.write_text(correct.replace("readback_verified", "readback_bypassed",1))
            with self.assertRaisesRegex(installer.Stop,"differs beyond"):
                installer.audit_fork(reference,output,"IDENTITY='FM-1_811'")
            output.write_text(correct)
            installer.audit_fork(reference,output,"IDENTITY='FM-1_811'")

    def test_refuses_damaged_source_writer_or_wrong_app(self):
        a,b,meta,crate,mods=installer.inspect(self.parent,self.target)
        with patch.object(installer.previous.prior.base,"codesign",return_value=None):
            installer.install(a,b,meta,crate,mods)
        (installer.runtime(b)/"beta100_sample_swap.py").write_text("damaged")
        with self.assertRaisesRegex(installer.Stop,"original complete"):
            installer.verify(a,b,meta,crate,mods)
        metadata=self.parent/"Contents/Info.plist"
        change=dict(plistlib.loads(metadata.read_bytes()),CFBundleName="WRONG")
        metadata.write_bytes(plistlib.dumps(change))
        with self.assertRaisesRegex(installer.Stop,"not complete"):
            installer.inspect(self.parent,self.root/"other.app")

if __name__=="__main__":
    unittest.main()
