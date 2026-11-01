STAGE X — JIELI OBJDUMP FLAG FIX 1

Root cause: JieLi /opt/jieli/common/bin/objdump rejects GNU -dr.
The original -j .ram_text section option is not assumed supported.

Replacement: scripts/audit-fm790-ram-path.py uses only -d,
then isolates the disassembled .ram_text region on the host.
Unrecognised/incomplete RAM disassembly remains a hard STOP.

No firmware source, flash images, storage addresses or write permissions change.
This is ONLY an offline ELF audit script, NOT an installation or flash approval.
The tool cannot prove manufacturer VM region ownership.
