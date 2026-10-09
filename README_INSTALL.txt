FM-1 B-BOY — Beta 4.5 source patch FIX3 (source only, NOT FLASHABLE)
===================================================================

Purpose: correct the inherited FM-1_940 -> FM-1_945 linked-image validation
marker. This corrects the strict FIX1 abort:
  STOP: Beta 4.5 could not identify the SINGLE inherited FM-1_940 linker marker guard

Root cause: The inherited Beta 4.3.2 builder defines a list of required linked
firmware byte markers. Python may compile the entire literal list into ONE
tuple in build_app.__code__.co_consts. FIX1 checked only stand-alone constants.
It found zero markers despite the list being present and correctly refused.

FIX2 matches the actual list-of-markers compiler representation as well as the
stand-alone-constant representation. It checks the inherited validator's
required_markers/marker_missing variables, original failure message, stock OTA
and success marker neighbours; exactly one old product ID must be present.
It replaces only that ID byte string in a CLONE of the in-memory builder.
Everything else in the linked-app marker list and all other compiler, size,
stock/recovery and package checks remain active. Ambiguous/unexpected builders
stop, rather than bypassing a check.

Use in Terminal:
  cd /Users/frien/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta45_Source_Patch_FIX3.zip -d .
  bash ./scripts/build-hardware-beta45-macos.sh

The ZIP changes only Beta 4.5 files; it does not overwrite any Beta 4.4 source,
package, build or preflight reports. It requires the user's existing Beta 4.4
source + official stock V15 image + JieLi compiler (or Docker) on the Mac.

Once the build succeeds, upload ALL THREE for independent review:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta45.fwsc
  hardware/ac791n/build/Beta45_Build_Report.txt
  hardware/ac791n/build/Beta45_Preflight.txt

DO NOT FLASH until the new candidate package and reports have been reviewed.

Local verification: Python AST/compile tests, static Beta 4.5 source contract
and isolated linked-marker regression tests. The *real* JieLi cross-compile and
hardware run cannot be performed here without the frozen stock firmware,
assets and toolchain from the Mac. The source patch is NOT firmware.

FIX3 — INHERITED SOURCE-BANK STARTUP IDENTITY
---------------------------------------------
On some build chains the inherited Beta 4.3.2 source-bank guard still expects
"BBOY STARTUP 940" while Beta 4.5 correctly produces "BBOY STARTUP 945".
FIX2 assumed it expected the older 932 label. FIX3 reads the exact historical
marker required by the real inherited source-bank validator (932 or 940) and
runs that complete validator on a temporary copy with only its startup token
normalised. No audio data or payload validation is suppressed. The actual
compiled firmware keeps 945, and its compiled-identity + stale-marker checks
still run independently.
