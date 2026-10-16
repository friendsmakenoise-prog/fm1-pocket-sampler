B-BOY BETA 7.3 — MAC BUILD VALIDATOR HAND-OFF FIX 1
==================================================

Failure repaired:
ValueError: STOP: reverse audit does not match FM-1_752 parent

The inherited 7.2.1 validator strips '#include "bb721_arp_bridge.c"'
before invoking the injected sync.shadow_for_inherited hook. The 7.3 reverse
fingerprint verifies the FULL 752 source, which still has that bridge include.

Fix:
- Ephemeral source validator restores the bridge include at its exact anchor,
  reverse-checks the exact pinned 752 SHA, then removes the include again to
  invoke the existing Beta72/Stage G audit. Real firmware source is untouched.
- Adds one test reproducing the original failure and checking rejection of
  corrupt source and wrong validator call order.
- Does not change the workflow source transformation or any compiled C.

Overlay this ZIP AFTER the original Beta73_Workflow_Source_Patch.zip.

Four commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta73_Build_Validator_Fix1.zip
  python3 -m unittest discover -s tests -p 'test_beta73_workflow.py' -v
  bash ./scripts/build-beta73-workflow-macos.sh

Expected unit tests: 7 OK. Build requires your existing stock/ref998/ref999
files and JieLi AC791N toolchain. No firmware flashing until independent audit
of the newly Mac-built Beta73_Workflow_Review_Bundle.zip.
