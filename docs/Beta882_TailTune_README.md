# B-Boy Beta 8.8.2 — FM-1_781 (REVIEW ONLY)

This small patch applies **only** to the exact FM-1_780 source from the independently
reviewed Beta 8.8.1 build. It inherits the exact 773 → 775 → 778 → 779 → 780
source lineage, firmware product identities, boot protection, original JLFS sample
bank carry-forward and existing ROM/SRAM headroom gates. No device writes.

## Musical changes

- FX1 K2 feedback maximum **78%** (previously 88%). Original initial 32% unchanged.
- Older restored values above 78% are normalised in the audio-block prepare routine
  before any cached-BPM/mode early return. This keeps displayed value and actual
  feedback consistent without altering the USB/project format.
- FX1 maximum post-send tail **5.0 seconds** (220,500 audio frames).
- The last **16,384 frames (~371.5 ms)** of the tail gently fade the **audible wet
  return only**, using a power-of-two shift; the original dry output is not faded.
- Existing FM-1_780 8-sample wet interpolation, gritty G.711 feedback and
  2,560-byte mono μ-law delay ring remain unchanged.

The tail countdown starts after the final nonzero send, and a subsequent send
restarts the 5-second countdown. The fade cannot run while there is an active
nonzero delay send. This is deliberately a musical-length change, not a RAM-saving
feature: it allocates no additional DSP state.

## Test / build on Mac (four Terminal lines)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta882_FM781_TailTune_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta882*.py' -v
bash ./scripts/build-beta882-tail-tune-macos.sh
```

Send `hardware/ac791n/build/Beta882_TailTune_Review_Bundle.zip` for an
independent FWSC/ROM-bank/identity/resource audit. **DO NOT FLASH** until
reviewed. Keep your tested FM-1_780 available for recovery.

## Safety caveats

- Native tests are illustrative and do not verify CPU usage on pi32v2.
- A full JieLi firmware link requires your own Mac's pinned toolchain and stock
  images; the source ZIP does not contain a flashable firmware.
- Avoid assuming the new 5-second tail will be audible at low feedback, where
  repeats may decay well before the timer expires.
- Companion firmware detection might require FM-1_781 to be whitelisted.
