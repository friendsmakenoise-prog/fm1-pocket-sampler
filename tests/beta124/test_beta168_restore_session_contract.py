"""B168 pure model: one real HOME+SELECT per future verified restore job.

This is NOT wired to current FM821: its per-BEGIN physical gates remain.
"""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion")]
import bboy_beta168_restore_session_contract as b

class OneGestureReviewContract(unittest.TestCase):
    def setUp(self):
        self.items=(
            b.Item("SAMPLE_03","A",0x11111111,"a"*64,"b"*64,76800),
            b.Item("DX7_04","DX7_BASS",0x22222222,"c"*64,"d"*64,8192),
            b.Item("DRUM_05","02",0x33333333,"e"*64,"f"*64,4096),
        )
        self.plan=b.Plan("FM-1_821","FM821-UNIT-0001","3"*64,self.items)
        self.plan.validate()

    def lease(self,*,cap=True):
        return b.ReviewLease(self.plan,feature_advertised=cap,
                             firmware="FM-1_821",device_id="FM821-UNIT-0001")

    def arm(self,lease,now=100):
        lease.arm(physical_home_select=True,transport_idle=True,
                  device_home_page=True,token=b"unique-token-16B!",now=now,
                  manifest_sha256=self.plan.sha256())

    def begin(self,lease,item,nonce,now):
        return lease.begin(service=item.service,target=item.target,
                 begin_crc32=item.begin_crc32,firmware=self.plan.firmware,
                 device_id=self.plan.device_id,token=b"unique-token-16B!",
                 nonce=nonce,transport_idle=True,device_home_page=True,now=now)

    def finish(self,lease,item,nonce,now):
        lease.finish(nonce=nonce,now=now,
                     expected_after_sha256=item.after_sha256,
                     physically_readback_verified=True)

    def test_current_fm821_never_advertises_lease(self):
        with self.assertRaisesRegex(b.Stop,"not advertised"):
            self.lease(cap=False)
        self.assertTrue(b.device_requires_per_begin_confirmation({}))
        self.assertTrue(b.device_requires_per_begin_confirmation({
            "identity":"FM-1_821",
            "restore_session_contract":b.FEATURE,
            "device_side_implementation_audited":True}))
        self.assertTrue(b.device_requires_per_begin_confirmation(None))

    def test_one_physical_gesture_all_three_verified_transactions(self):
        lease=self.lease()
        self.arm(lease)
        self.assertEqual(lease.state,"ARMED")
        for i,item in enumerate(self.items):
            nonce=123+i
            self.assertEqual(self.begin(lease,item,nonce,101+i*10),item)
            self.assertEqual(lease.state,"IN_FLIGHT")
            lease.progress(nonce=nonce,now=103+i*10)
            self.finish(lease,item,nonce,105+i*10)
        self.assertTrue(lease.complete)
        self.assertIsNone(lease._token)
        self.assertEqual(lease.index,3)

    def test_plan_sha_binds_order_device_source_and_expected_targets(self):
        h=self.plan.sha256()
        self.assertEqual(len(h),64)
        for modify in (
            b.Plan("FM-1_821","FM821-UNIT-0002","3"*64,self.items),
            b.Plan("FM-1_821","FM821-UNIT-0001","9"*64,self.items),
            b.Plan("FM-1_821","FM821-UNIT-0001","3"*64,
                   (self.items[0],self.items[1])),
        ):
            self.assertNotEqual(modify.sha256(),h)
        self.assertEqual(self.plan.canonical_bytes(),self.plan.canonical_bytes())

    def test_missing_home_select_idle_or_home_page_fails(self):
        for flag in ("physical_home_select","transport_idle","device_home_page"):
            kwargs=dict(physical_home_select=True,transport_idle=True,
                        device_home_page=True,token=b"unique-token-16B!",
                        now=100,manifest_sha256=self.plan.sha256())
            kwargs[flag]=False
            with self.subTest(flag=flag):
                with self.assertRaisesRegex(b.Stop,"physical HOME"):
                    self.lease().arm(**kwargs)

    def test_wrong_manifest_or_small_token_fails_before_any_begin(self):
        x=self.lease()
        with self.assertRaisesRegex(b.Stop,"manifest"):
            x.arm(physical_home_select=True,transport_idle=True,
                  device_home_page=True,token=b"unique-token-16B!",
                  now=100,manifest_sha256="0"*64)
        with self.assertRaisesRegex(b.Stop,"token"):
            x.arm(physical_home_select=True,transport_idle=True,
                  device_home_page=True,token=b"short",now=100,
                  manifest_sha256=self.plan.sha256())

    def test_second_or_unplanned_begin_is_rejected(self):
        x=self.lease();self.arm(x)
        self.begin(x,self.items[0],11,101)
        with self.assertRaisesRegex(b.Stop,"no session authorisation"):
            self.begin(x,self.items[1],12,102)

    def test_wrong_order_target_previous_bank_crc_revokes_authorisation(self):
        for wrong in (
            self.items[1],
            b.Item("SAMPLE_03","B",0x11111111,"a"*64,"b"*64,76800),
            b.Item("SAMPLE_03","A",0x11111112,"a"*64,"b"*64,76800),
        ):
            with self.subTest(wrong=wrong):
                x=self.lease();self.arm(x)
                with self.assertRaisesRegex(b.Stop,"revoked"):
                    self.begin(x,wrong,11,101)
                self.assertEqual(x.state,"REVOKED")
                self.assertIsNone(x._token)

    def test_wrong_identity_device_or_token_revokes(self):
        for field,value in (("firmware","FM-1_820"),
                            ("device_id","OTHER-DEVICE-01"),
                            ("token",b"wrong-token-16B!")):
            x=self.lease();self.arm(x)
            kw={"service":self.items[0].service,"target":self.items[0].target,
                "begin_crc32":self.items[0].begin_crc32,
                "firmware":self.plan.firmware,"device_id":self.plan.device_id,
                "token":b"unique-token-16B!","nonce":11,
                "transport_idle":True,"device_home_page":True,"now":101}
            kw[field]=value
            with self.subTest(field=field):
                with self.assertRaisesRegex(b.Stop,"revoked"):
                    x.begin(**kw)
                self.assertEqual(x.state,"REVOKED")

    def test_outside_home_or_transport_started_revokes(self):
        for field in ("transport_idle","device_home_page"):
            x=self.lease();self.arm(x)
            kw={"service":self.items[0].service,"target":self.items[0].target,
                "begin_crc32":self.items[0].begin_crc32,
                "firmware":self.plan.firmware,"device_id":self.plan.device_id,
                "token":b"unique-token-16B!","nonce":11,
                "transport_idle":True,"device_home_page":True,"now":101}
            kw[field]=False
            with self.assertRaisesRegex(b.Stop,"revoked"):
                x.begin(**kw)

    def test_inactivity_and_absolute_timeout_are_not_permanently_extended(self):
        x=self.lease();self.arm(x)
        with self.assertRaisesRegex(b.Stop,"expired"):
            self.begin(x,self.items[0],11,100+b.MAX_IDLE_SECONDS)
        self.assertEqual(x.state,"REVOKED")
        x=self.lease();self.arm(x)
        self.begin(x,self.items[0],11,101)
        for i in range(1,35):
            x.progress(nonce=11,now=100+i*100)
        with self.assertRaisesRegex(b.Stop,"expired"):
            x.progress(nonce=11,now=100+b.MAX_JOB_SECONDS)
        self.assertEqual(x.state,"REVOKED")

    def test_tampered_completion_cannot_arm_next(self):
        for args in (
            {"expected_after_sha256":"0"*64,"physically_readback_verified":True},
            {"expected_after_sha256":self.items[0].after_sha256,
             "physically_readback_verified":False},
        ):
            x=self.lease();self.arm(x);self.begin(x,self.items[0],11,101)
            with self.assertRaisesRegex(b.Stop,"revoked"):
                x.finish(nonce=11,now=102,**args)
            self.assertEqual(x.index,0)
            self.assertEqual(x.state,"REVOKED")

    def test_wrong_nonce_blocks_progress_and_finish(self):
        x=self.lease();self.arm(x);self.begin(x,self.items[0],11,101)
        with self.assertRaisesRegex(b.Stop,"matching active"):
            x.progress(nonce=12,now=102)
        with self.assertRaisesRegex(b.Stop,"matching active"):
            x.finish(nonce=12,now=102,
                     expected_after_sha256=self.items[0].after_sha256,
                     physically_readback_verified=True)
        self.assertEqual(x.index,0)

    def test_abort_powercycle_link_loss_always_revoke(self):
        for reason in ("abort","reboot","USB disconnect","power loss"):
            x=self.lease();self.arm(x)
            with self.assertRaisesRegex(b.Stop,"revoked"):
                x.stop(reason)
            self.assertEqual(x.state,"REVOKED")
            with self.assertRaisesRegex(b.Stop,"only be armed once"):
                self.arm(x)

    def test_max_operations_and_unknown_service_rejected(self):
        for bad in (
            b.Item("USB_GENERIC","A",1,"a"*64,"b"*64,16),
            b.Item("SAMPLE_03","D",1,"a"*64,"b"*64,76800),
            b.Item("DRUM_05","17",1,"a"*64,"b"*64,4096),
            b.Item("DRUM_05","02",1,"a"*64,"b"*64,229377),
            b.Item("DX7_04","DX7_BASS",1,"a"*64,"a"*64,8192),
        ):
            with self.subTest(bad=bad),self.assertRaises(b.Stop):
                bad.validate()
        with self.assertRaisesRegex(b.Stop,"duplicate"):
            b.Plan("FM-1_821","FM821-UNIT-0001","3"*64,
                   (self.items[0],self.items[0])).validate()

    def test_plan_order_and_version_fail_closed(self):
        with self.assertRaisesRegex(b.Stop,"deterministic"):
            b.Plan("FM-1_821","FM821-UNIT-0001","3"*64,
                   (self.items[2],self.items[0])).validate()
        with self.assertRaisesRegex(b.Stop,"wrong physical"):
            b.Plan("FM-1_820","FM821-UNIT-0001","3"*64,
                   self.items).validate()

    def test_no_real_send_path_or_device_access(self):
        source=(ROOT/"companion/bboy_beta168_restore_session_contract.py").read_text()
        for forbidden in (
            "mido.open_input(","mido.open_output(","send_firmware(",
            "ota_fwrite(","usb_write(","fl_erase(","M-UPGRADE(",
            "firmware.write_bytes(","os.system(","subprocess.run(",
        ):
            self.assertNotIn(forbidden,source)
        self.assertIn("return True\n",source[source.index(
            "def device_requires_per_begin_confirmation"):])
        self.assertEqual(b.FEATURE,"BB168_ONE_GESTURE_RESTORE_V1")

if __name__=="__main__":
    unittest.main()
