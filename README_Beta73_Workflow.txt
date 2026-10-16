FM-1 B-BOY BETA 7.3 - WORKFLOW / ARP REFINEMENTS - REVIEW ONLY

REQUIRES: Tested 7.2.1 checkout, original stock V15 and the 998/999 pinned reference FWSCs from your previous builds.
INSTALLED HARDWARE: FM-1_752, unchanged by this package.

1. cd ~/Documents/GitHub/fm1-pocket-sampler
2. unzip -o ~/Downloads/FM1_BBoy_Beta73_Workflow_Source_Patch.zip
3. python3 -m unittest discover -s tests -p 'test_beta73_workflow.py' -v
4. bash ./scripts/build-beta73-workflow-macos.sh

UPLOAD: hardware/ac791n/build/Beta73_Workflow_Review_Bundle.zip
DO NOT FLASH FM-1_753 BEFORE AN INDEPENDENT BINARY AUDIT.

REC while SEQ stopped: OFF -> STEP -> WAIT -> REC -> OVR -> OFF.
OFF: keys select and audition; no sequence modifications.
STEP: keys add events at selected edit cursor; use K2 to move cursor.
WAIT: first key starts transport recording; an ARP key only starts the transport, never leaves a raw first note.
REC/OVR: use PLAY to start record/overdub; PLAY stops. During playback REC toggles OVR/OFF.
Bass and FM synthesizer follow identical step-arm policy; drum pad selection always works without entering notes.
Bass ARP: UP, DOWN, UPDN, RND; 1/32,1/16,1/8,1/8T,1/16T. PRE cycles directions in Bass PERF.
Synth and bass sequencer pages both show printed ARP steps in orange squares.

The old 752 project format and USB transfer remain unchanged. New bass modes store in the existing field.
No physical persistent saving, FX or bank audio changes.
No JieLi toolchain or firmware build is available inside ChatGPT. After your Mac build, audit the actual candidate before flashing.
