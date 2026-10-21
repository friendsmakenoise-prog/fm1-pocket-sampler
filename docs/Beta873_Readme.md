# B-BOY Beta 8.7.3 / FM-1_777 — Cooperative LED Refresh (REVIEW ONLY)

**Purpose:** Reduce visible swept/strobing panel LEDs during sequencer, encoder and LCD workload.

**Change:** Preserve FM-1_776 foreground key/input sampling. When the foreground loop is busy, use existing cooperative `bb_audio_service()` callbacks to refresh *only LED columns*, not to read/debounce buttons. A LED-only pass is eligible after **12 ms** since the last scan, skips any pending audio DMA half, never runs while GPIO scan is active, and retains the same column GPIO order. Replace adaptive 32–72 µs dwell with fixed **40 µs** dwell per column, including the FM-1_776 50% available-button PWM within that pulse. Normal key scans and their input-frame commit stay intact.

**Limitations:** This is NOT hardware-timer PWM and cannot guarantee 12 ms maximum refresh when `bb_audio_service()` itself is blocked by prolonged rendering/USB activity. It may incur additional CPU in those gaps. The 12 ms target is an eligibility threshold, not a hard real-time period. The hardware must confirm whether this cures observed flicker without audio overruns.

**Audio and storage:** FM-1_775 punch compressor, FM-1_776 chop bounds, user FM-1_774 three-bank payload, USB Project Sync, delay, beat repeat and OTA recovery are carried through the original pinned builder. No audio engine changes. No new buffer. Historic 16K app guard and original RAM limits are unchanged.

**Local tests:** `python3 -m unittest discover -s tests -p 'test_beta873*.py' -v`.

**Mac build (not an install):** `bash ./scripts/build-beta873-led-refresh-macos.sh`.

**Upload:** `hardware/ac791n/build/Beta873_LEDRefresh_Review_Bundle.zip`, or on memory gate failure `hardware/ac791n/build/Beta873_LEDRefresh_Resource_Diagnostic.txt`.

**Rollback:** FM-1_776 (hardware-proven baseline) and FM-1_775 remain untouched. Do NOT install 777 without independent linked binary audit and matching Companion firmware recognition. STOP if normal notes or button response change, the lights keep strobing, or CPU/audio glitches return.

Exact source SHA256 776: `37ce6ba09913cbe50588b0a85b88a436fc6af0d4533318a3c155479206bae9a5` 777: `3080ea969106f31890de5a132cca9c3dab6f90082f9f29986271340a4b58f288`.
