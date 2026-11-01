M-VAVE FM-1 — Stage AL: targeted Sloop/OEM/B-Boy storage boundary trace

PURPOSE:
Read the specific local Sloop sample/storage/flash HAL sources and compare them
with the authenticated FM-1_793 review bundle's inherited B-Boy journal code.
The generated report includes line-numbered excerpts and SHA-256 fingerprints,
plus a focused inventory of additional Sloop firmware files referencing flash.
It is for engineering review ONLY, not evidence of ownership or permission.

FOUR MAC COMMANDS:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAL_BoundaryTrace_SOURCE.zip
python3 scripts/stageal_boundary_trace.py --repo . --bundle ~/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip --out hardware/ac791n/build/StageAL_Boundary_Trace_Report.txt
cat hardware/ac791n/build/StageAL_Boundary_Trace_Report.txt

This script does NOT compile, flash, communicate with a device, write NOR,
run binaries from the review bundle, connect to USB or MIDI, or alter sources.
It reads local files and writes only its named report. The report can include
source excerpts, so review it before sharing outside the project.

Submit StageAL_Boundary_Trace_Report.txt for the next source-level review.
STOP / HOLD is expected for firmware write approval.
