#!/usr/bin/env python3
"""B324 historical B309/B310 CPU0 join / CPU1 ACK trace audit: NO FWSC.
Original global emulator steps are NOT real hardware timer ticks or WCET.
The separate B324 admission rule is source-only until all costs are calibrated.
"""
from __future__ import annotations
import argparse,hashlib,json,pathlib,statistics,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
B309="B309_CPU0_JOIN_CPU1_SUCCESS_EMULATOR_REVIEW_ONLY.zip"
B310="B310_CPU1_ACK_CPU0_GUARDED_JOIN_EMULATOR_REVIEW_ONLY.zip"
SHA309="8a9b708b648a2bd18c222dca0889a867bb7c4212fb24bc271c85d4be6cf73bc6"
SHA310="57a14085d680963d0b0509757d478ed6975a06e7710ed6e898c5d78e923ad52e"
CASES={"parallel_16","parallel_16_retrigger","parallel_4",
       "parallel_4_retrigger","parallel_digest_fault"}
OUTPUT="B324_CPU0_CPU1_MIX_AWARE_SYMBIOSIS_READ_ONLY.zip"
def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError("STOP B324: "+msg)
def archive(path:pathlib.Path,expected:str):
    need(path.is_file() and sha(path.read_bytes())==expected,
         "exact native emulator ZIP digest drift: "+path.name)
    z=zipfile.ZipFile(path);names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names)) and
         all(not n.startswith("/") and ".." not in n.split("/") for n in names),
         "ZIP CRC/unsafe duplicate or traversal member")
    return z
def interpret(a,b):
    need(set(a)==set(b)==CASES,"B309/B310 workload case drift")
    jobs=[]
    for case in sorted(CASES):
      for v in ("b301","b307"):
        need(a[case][v]["global_emulator_steps_not_calibrated_time"] is True
             and b[case][v]["emulator_steps_not_hardware_timer_ticks"] is True,
             "must not treat emulator global steps as hardware TIMER")
        aa=a[case][v]["jobs"];bb=b[case][v]["jobs"]
        need(len(aa)==len(bb)==(1 if case=="parallel_digest_fault" else 4),
             "case job count not expected")
        for x,y in zip(aa,bb):
          need(x["job"]==y["job"]
             and x["snapshot"]==y["snapshot_global_step"]
             and x["cpu0_join_entry"]==y["cpu0_join_entry_global_step"]
             and x["cpu1_compute_start"]==y["cpu1_compute_start_global_step"]
             and x["cpu1_worker_start"]==y["cpu1_worker_start_global_step"]
             and x["cpu1_compute_success"]<=y["cpu1_ack_store_instruction_global_step"]
             and x["snapshot"]<=x["cpu0_join_entry"]
             and x["cpu1_compute_start"]<=x["cpu1_compute_success"],
             "B309 compute and B310 ACK trace mismatch")
          ackgap=(y["cpu1_ack_store_instruction_global_step"]-
                  y["cpu0_join_entry_global_step"])
          need((ackgap>0)==bool(y["join_before_ack_store_instruction"]),
               "CPU0 join/CPU1 ACK ordering receipt mismatch")
          jobs.append(dict(workload=case,version=v,job=x["job"],
             snapshot_to_join_emulator_steps=x["cpu0_join_entry"]-x["snapshot"],
             cpu1_compute_emulator_steps=x["cpu1_compute_success"]-x["cpu1_compute_start"],
             join_to_ack_emulator_steps=ackgap,join_before_cpu1_ack=ackgap>0))
    counts={}
    for v in ("b301","b307"):
      rows=[x for x in jobs if x["version"]==v]
      counts[v]=dict(jobs=len(rows),
         join_before_ack=sum(x["join_before_cpu1_ack"] for x in rows),
         ack_before_or_at_join=sum(not x["join_before_cpu1_ack"] for x in rows),
         median_snapshot_to_join_emulator_steps=statistics.median(
             x["snapshot_to_join_emulator_steps"] for x in rows),
         by_workload={c:dict(
           jobs=sum(x["workload"]==c for x in rows),
           join_before_ack=sum(x["workload"]==c and x["join_before_cpu1_ack"] for x in rows))
           for c in sorted(CASES)})
    need(counts["b301"]["jobs"]==counts["b307"]["jobs"]==17
         and counts["b301"]["join_before_ack"]==17
         and counts["b307"]["join_before_ack"]==8,
         "accepted 17-job trace ordering differs")
    for c in ("parallel_16","parallel_16_retrigger"):
      need(counts["b307"]["by_workload"][c]["join_before_ack"]==4,
           "heavy drum job order changed")
    for c in ("parallel_4","parallel_4_retrigger","parallel_digest_fault"):
      need(counts["b307"]["by_workload"][c]["join_before_ack"]==0,
           "light drum job order changed")
    return dict(status="PASS B324 34 CROSS-VERIFIED TWO-CORE EMULATOR JOBS / NO TIMER CALIBRATION",
       b309_sha256=SHA309,b310_sha256=SHA310,counts=counts,jobs=jobs,
       emulator_steps_are_hardware_ticks=False,
       real_sample_C_workload_simulated=False,
       post_join_sample_C_wcet_calibrated=False,
       cpu1_job_wcet_calibrated=False,hardware_timer_frequency_calibrated=False,
       adaptive_cpu0_second_voice_enabled=False,
       hardware_deadline_safe_proven=False,
       original_cpu1_mailbox_and_20byte_link_untouched=True,
       firmware_generated=False,flash_approved=False,device_access=False)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--b309",type=pathlib.Path)
    ap.add_argument("--b310",type=pathlib.Path)
    ap.add_argument("--out",type=pathlib.Path)
    args=ap.parse_args()
    def locate(name,explicit):
       for p in (explicit,ROOT/"hardware/ac791n/build"/name,
                 pathlib.Path("/mnt/data")/name,pathlib.Path.home()/"Downloads"/name):
           if p is not None and p.is_file():return p
       raise ValueError("STOP B324 missing exact owner archive: "+name)
    with archive(locate(B309,args.b309),SHA309) as a,archive(locate(B310,args.b310),SHA310) as b:
       ra=json.loads(a.read("receipt.json"));rb=json.loads(b.read("receipt.json"))
       need(ra.get("guards_pass") is True and rb.get("guards_pass") is True
            and ra.get("emulator_cases_passed")==18
            and rb.get("emulator_cases_passed")==18
            and rb.get("hardware_timing_proven") is False
            and rb.get("ack_memory_visibility_proven") is False
            and rb.get("hardware_deadline_safe_proven") is False,
            "owner B309/B310 acceptance boundaries drift")
       result=interpret(json.loads(a.read("job_timeline_global_steps.json")),
                        json.loads(b.read("cpu0_join_cpu1_ack_global_steps.json")))
    hdr=(ROOT/"scripts/b324_mix_aware_admission.h").read_bytes()
    test=(ROOT/"tests/b324_mix_aware_admission_host.c").read_bytes()
    for required in (b"!s->calibration_valid",b"post_join_cpu0_wcet_ticks",
                     b"cpu1_remaining_wcet_ticks",b"uint64_t to_finish=",
                     b"B324_REVIEW_JOB_TICKS 24000u",b"B324_REVIEW_HALF_TICKS 120000u"):
        need(required in hdr,"mix-aware fail-closed source guard drift")
    need(b"300000u" in test,"300k adversarial admission tests absent")
    result.update(header_sha256=sha(hdr),host_C_test_sha256=sha(test))
    out=args.out or ROOT/"hardware/ac791n/build"/OUTPUT
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
       z.writestr("receipt.json",json.dumps(result,sort_keys=True,indent=2)+"\n")
       z.writestr("b324_mix_aware_admission.h",hdr)
       z.writestr("b324_mix_aware_admission_host.c",test)
       z.writestr("README_REVIEW_ONLY.txt",
           "Historical CPU0 join/CPU1 ACK ordering only; no calibrated timing.\n"
           "Mix-aware admission reserves post-join FM, A/B/C + FX and DMA.\n"
           "Uncalibrated CPU1/CPU0 WCET or additional sample C cost means deny.\n"
           "No FM857 changes, no firmware, no USB or flash.\n")
    with zipfile.ZipFile(out) as z:need(z.testzip() is None,"output CRC damaged")
    print(result["status"])
    print("B301 CPU0 join-before-ACK:",result["counts"]["b301"]["join_before_ack"],"/17")
    print("B307 CPU0 join-before-ACK:",result["counts"]["b307"]["join_before_ack"],"/17")
    print("UPLOAD:",out)
    return 0
if __name__=="__main__":raise SystemExit(main())
