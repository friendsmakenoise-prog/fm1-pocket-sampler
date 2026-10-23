FM-1 B-BOY Beta 8.8.1 / FM-1_780 — FINAL LINKED RESOURCE CHECK
===============================================================
Status: READ-ONLY. Does not build, flash, erase or communicate with FM-1.

The supplied Beta881_DelayDeclick_Review_Bundle.zip has already passed an
independent structural/source/sample/boot-membership binary comparison against
the uploaded Beta880_MemoryRecovery_Review_Bundle.zip. The missing number is
the *actual final* linked .data+.bss footprint and fast-code RAM on the Mac.

Use after your successful Beta881 Mac firmware build:

  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta881_FinalELF_Resource_Audit.zip
  python3 -m unittest discover -s tests -p 'test_beta881_linked_resource_audit.py' -v
  python3 ./scripts/report-beta881-linked-resources.py

Send hardware/ac791n/build/Beta881_Linked_Resources_FINAL.txt.

Resource audit intentionally reads bboy_beta43.elf, NOT the earlier Beta35
ELF. It validates exact FM-1_780 FWSC and generated-source hashes and compares
the raw linked .bin against the packaged app byte-for-byte OUTSIDE precisely:
- the 230,400-byte pinned bank at 0x4846F (whole-bank SHA pinned);
- the exact 13-byte historical FM/poly caption at 0x815C6;
- the TWO eight-byte fixed-product ID strings at 0x80FD8 and 0x81A7A.
The rest must be identical, including the code and USB recovery service.
Any unanticipated difference is a STOP, not an allowed mutation.

The RAM budget is still 98,304 bytes and fast-code bound is 24,576 bytes;
there is also an additional sanity check against the approved 779 RAM figures.
The script does NOT modify the firmware or claim hardware/CPU approval.
No recompile needed. Retain your installed FM-1_779 until review completes.
