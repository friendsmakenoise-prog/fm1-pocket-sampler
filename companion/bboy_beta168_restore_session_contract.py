"""B168: pure host-side CONTRACT MODEL for future one-gesture restore.

NOT CONNECTED TO LIVE FM821, NOT an implemented device authorisation.
The current FM821 firmware requires physical HOME+SELECT at EACH
destructive BEGIN for A/B/C, DX7/Bass and 16-pad drum transactions.

This model defines a future bounded device-enforced lease that will
permit precisely one ordered, hash-pinned Restore Profile job after
a single real HOME+SELECT gesture. Until firmware advertises, implements
and has independently passed the corresponding device protocol, the
full Companion MUST use its existing strict per-BEGIN confirmation.
No I/O, USB, MIDI, file/NOR/flash writes or runtime sender monkeypatching.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json

CURRENT_FIRMWARE="FM-1_821"
FEATURE="BB168_ONE_GESTURE_RESTORE_V1"
SUPPORTED_SERVICES=frozenset(("SAMPLE_03","DX7_04","DRUM_05"))
MAX_OPERATIONS=20                    # A/B/C + DX7/Bass + 16 physical pads
MAX_JOB_SECONDS=3600                 # bounded absolute lease lifetime
MAX_IDLE_SECONDS=120                 # must receive verified progress
MAX_ITEM_BYTES={"SAMPLE_03":76800,"DX7_04":8192,"DRUM_05":229376}
MIN_TOKEN_BYTES=16

class Stop(ValueError):
    pass

def need(value,why):
    if not value:raise Stop("STOP B168 ONE-GESTURE REVIEW: "+why)

def _digest(value):
    return type(value) is str and len(value)==64 and all(c in "0123456789abcdef" for c in value)

@dataclass(frozen=True)
class Item:
    service:str
    target:str
    begin_crc32:int
    before_sha256:str
    after_sha256:str
    bytes:int

    def validate(self):
        need(self.service in SUPPORTED_SERVICES,"unsupported USB/NOR service")
        if self.service=="SAMPLE_03":
            need(self.target in "ABC" and len(self.target)==1,"invalid sample slot")
        elif self.service=="DX7_04":
            need(self.target=="DX7_BASS","invalid DX7/Bass bank ID")
        else:
            need(len(self.target)==2 and self.target.isdigit()
                 and 1<=int(self.target)<=16,"invalid physical drum pad")
        need(type(self.begin_crc32) is int and 0<=self.begin_crc32<=0xFFFFFFFF,
             "invalid pinned BEGIN CRC")
        need(_digest(self.before_sha256) and _digest(self.after_sha256)
             and self.before_sha256!=self.after_sha256,
             "missing/distinct before/after SHA256")
        need(type(self.bytes) is int and 0<self.bytes<=MAX_ITEM_BYTES[self.service],
             "invalid payload/known bank geometry")

@dataclass(frozen=True)
class Plan:
    firmware:str
    device_id:str
    before_restore_sha256:str
    items:tuple[Item,...]

    def validate(self):
        need(self.firmware==CURRENT_FIRMWARE,"wrong physical FM821 identity")
        need(type(self.device_id) is str and len(self.device_id)>=8
             and len(self.device_id)<=64,"unbound hardware identifier")
        need(_digest(self.before_restore_sha256),
             "complete Before Restore snapshot digest required")
        need(type(self.items) is tuple and 1<=len(self.items)<=MAX_OPERATIONS,
             "nonempty complete ordered restore plan required")
        seen=set()
        for item in self.items:
            need(type(item) is Item,"invalid manifest component")
            item.validate()
            marker=(item.service,item.target)
            need(marker not in seen,"duplicate physical write target")
            seen.add(marker)
        # Exact restore-order contract, as in original Restore Profile:
        # ordered A,B,C then one DX7/Bass then ascending physical drum pads.
        ordering={"SAMPLE_03":0,"DX7_04":1,"DRUM_05":2}
        keys=[(ordering[x.service],ord(x.target)-ord("A") if
               x.service=="SAMPLE_03" else
               0 if x.service=="DX7_04" else int(x.target)) for x in self.items]
        need(keys==sorted(keys),"write plan not in deterministic safe order")

    def canonical_bytes(self):
        self.validate()
        doc={"contract":FEATURE,"firmware":self.firmware,
             "device":self.device_id,"before_restore_sha256":self.before_restore_sha256,
             "items":[{"service":x.service,"target":x.target,
                       "begin_crc32":x.begin_crc32,
                       "before_sha256":x.before_sha256,
                       "after_sha256":x.after_sha256,
                       "bytes":x.bytes} for x in self.items]}
        return json.dumps(doc,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()

    def sha256(self):
        return sha256(self.canonical_bytes()).hexdigest()

class ReviewLease:
    """Deterministic model for separately implemented future firmware.

    A real FM821 cannot and MUST NOT use this to authorise writes.
    Device firmware must enforce these transitions using its own clock,
    physical button read, USB source binding and protected flash gates.
    """

    def __init__(self,plan:Plan,*,feature_advertised:bool,firmware:str,device_id:str):
        plan.validate()
        need(feature_advertised is True,
             "actual device has not advertised independently audited capability")
        need(firmware==plan.firmware and device_id==plan.device_id,
             "connected device differs from pinned restore plan")
        self.plan=plan
        self.state="PREPARED"
        self.index=0
        self._time_origin=None
        self._last_activity=None
        self._token=None
        self._inflight_nonce=None

    def _revoke(self,why):
        self.state="REVOKED"
        self._token=None
        self._inflight_nonce=None
        raise Stop("restore authorisation permanently revoked: "+why)

    def _valid_time(self,now):
        need(type(now) in (int,float) and now>=0,"monotonic time required")
        if self._time_origin is not None and (
           now<self._last_activity or
           now-self._time_origin>=MAX_JOB_SECONDS or
           now-self._last_activity>=MAX_IDLE_SECONDS):
            self._revoke("expired, clock moved backwards or USB inactive")

    def arm(self,*,physical_home_select:bool,transport_idle:bool,
            device_home_page:bool,token:bytes,now:float,manifest_sha256:str):
        need(self.state=="PREPARED","lease can only be armed once")
        self._valid_time(now)
        need(physical_home_select is True and transport_idle is True
             and device_home_page is True,
             "fresh physical HOME+SELECT at stopped HOME mandatory")
        need(type(token) is bytes and len(token)>=MIN_TOKEN_BYTES,
             "unique unpredictable per-session device token required")
        need(manifest_sha256==self.plan.sha256(),
             "firmware/host immutable restore manifest SHA disagreed")
        self.state="ARMED"
        self._time_origin=now
        self._last_activity=now
        self._token=token

    def begin(self,*,service:str,target:str,begin_crc32:int,
              firmware:str,device_id:str,token:bytes,nonce:int,
              transport_idle:bool,device_home_page:bool,now:float):
        self._valid_time(now)
        need(self.state=="ARMED","no session authorisation for BEGIN")
        if transport_idle is not True or device_home_page is not True:
            self._revoke("unsafe physical transport or page")
        if (firmware!=self.plan.firmware or device_id!=self.plan.device_id
            or token!=self._token):
            self._revoke("wrong device, firmware or session token")
        need(type(nonce) is int and 1<=nonce<=16383,
             "invalid original USB service 14-bit nonce")
        expected=self.plan.items[self.index]
        if (service,target,begin_crc32)!=(expected.service,expected.target,
                                         expected.begin_crc32):
            self._revoke("unexpected target, previous-bank CRC or write order")
        # One authorised item per BEGIN, never fall through to an
        # unchecked next BEGIN if this transaction gets stuck.
        self._inflight_nonce=nonce
        self.state="IN_FLIGHT"
        self._last_activity=now
        return expected

    def progress(self,*,nonce:int,now:float):
        self._valid_time(now)
        need(self.state=="IN_FLIGHT" and nonce==self._inflight_nonce,
             "progress without matching active NOR transaction")
        self._last_activity=now

    def finish(self,*,nonce:int,now:float,expected_after_sha256:str,
               physically_readback_verified:bool):
        self._valid_time(now)
        need(self.state=="IN_FLIGHT" and nonce==self._inflight_nonce,
             "completion without matching active transaction")
        expected=self.plan.items[self.index]
        if (physically_readback_verified is not True or
            expected_after_sha256!=expected.after_sha256):
            self._revoke("post-write full physical readback/hash mismatch")
        self.index+=1
        self._last_activity=now
        self._inflight_nonce=None
        if self.index==len(self.plan.items):
            self.state="COMPLETE"
            self._token=None
        else:
            self.state="ARMED"

    def stop(self,why="abort/disconnect/reboot"):
        if self.state not in ("COMPLETE","REVOKED"):
            self._revoke(why)

    @property
    def complete(self):
        return self.state=="COMPLETE" and self.index==len(self.plan.items)

def device_requires_per_begin_confirmation(device_capabilities):
    """Safety gate for CURRENT installed FM821; don't fake capability.

    This purposely answers True unless a future *real device* reports
    both version and protocol on an independently audited route.
    No connection or live query is performed by this contract model.
    """
    if not isinstance(device_capabilities,dict):
        return True
    return not (
        device_capabilities.get("identity")==CURRENT_FIRMWARE and
        device_capabilities.get("restore_session_contract")==FEATURE and
        device_capabilities.get("device_side_implementation_audited") is True)
