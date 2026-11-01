STAGE X / FM-1_790 - READ-ONLY LINKED PI32V2 RAM/XIP INSPECTION

This is NOT a firmware patch, and it NEVER writes to or communicates with the FM-1.
It asks the pinned JieLi objdump tool already used to compile FM-1_790 to
produce the actual instructions from the exact linked ELF.

Why: ELF section placement proves bbu_erase4k_ram/bbu_prog_ram are in RAM,
but does not prove their inline helpers, calls, and literals remain accessible
with flash XIP disabled. The tool records the complete RAM disassembly.

Prerequisites: existing successful Stage W FM-1_790 Mac build, Docker Desktop,
and JieLi toolchain; exact Beta902 review ZIP in hardware/ac791n/build.

Run:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageX_FM790_RAM_Path_Audit.zip
  python3 scripts/audit-fm790-ram-path.py --self-test
  bash scripts/run-stageX-fm790-macos.sh

Then upload hardware/ac791n/build/StageX_FM790_RAM_Audit_Review_Bundle.zip.

No installation recommendation. 0xA0000..0xA3FFF remains inside manufacturer
VM allocation; the Stage M full-flash backups showing blank sectors are NOT
proof of B-Boy ownership or firmware-update retention. The audit parser is
conservative: absence of recognised direct external calls is not certification;
manual inspection of indirect calls, literals and RAM helper code is mandatory.
