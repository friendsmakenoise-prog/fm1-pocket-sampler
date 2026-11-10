# Beta 1.2.8A — DUSTY CRATE, shared desktop / future hardware design

**10 November 2026.** This is the first reversible visual/navigation
release for the COMPLETE B-BOY Companion. The owner specifically wants a
playful crate-digging, dusty, underground hip-hop identity and a visual
grammar that can later work on the FM-1's small screen. Do **not** change
the physical hardware firmware or theme yet.

## Character

A backroom sampler and well-used record crate, not an engineering
dashboard or glossy neon synthesiser. Original design vocabulary:
- black-asphalt background, graphite panels and worn label-stock text;
- warm burnt orange primary action/pad focus;
- muted oxidised green for project/history; chalky teal for samples;
- slight plum for DX7/Bass, used sparingly for categories;
- physical crate labels, old record grooves, simple pad outlines and
  step/bar meters rather than copyrighted artist artwork/logos;
- cheeky microcopy: **DIG / CHOP / FLIP / REPEAT**, never sacrificing
  clear button and device-risk language.

Token source: \`companion/bboy_beta128_theme.py\`.
The six category cards and decorative vinyl ring are drawn in native Tk,
not loaded from any image asset/font.

| Token | Hex | Intent |
|---|---|---|
| Ink | \`#161C1A\` | background; hardware black |
| Slate | \`#222A27\` | cards and record |
| Raised | \`#2C3631\` | controls |
| Stroke | \`#47554B\` | fine boundaries and grooves |
| Paper | \`#ECE4C9\` | legible body; hardware white |
| Dust | \`#B8B69F\` | secondary copy |
| Burnt orange | \`#D98A49\` | drum category, primary CTA |
| Moss | \`#829575\` | projects, history |
| Chalk teal | \`#83AB9B\` | A/B/C and recording |
| Plum | \`#A999BC\` | DX7 and Bass |

## Hardware continuity (LATER, NO HARDWARE CODE NOW)

The FM-1 display capabilities and actual firmware memory budget must
be measured before adding a theme. No assumption that the device can
show these desktop colours; target shapes should remain expressive
even in **1-bit black and white**. Scale typography/graphics down to
the real pixel dimensions and existing frame rate and source layout:
- vinyl circle becomes 2–3 nested 1px rings / small record icon;
- label bar becomes one simple high-contrast strip;
- pad category becomes a filled/outlined square plus a short word;
- workflow status becomes a compact bar meter and two-tone glyph;
- no textures, gradients, additional font file or bitmaps are required.

Palette is for Companion only. **Never introduce another full-time
framebuffer, DSP load, animated LEDs or a firmware memory regression**
to achieve aesthetics. No artist-specific visual copying.

## Shipped in Beta 1.2.8A source

- New \`bboy_beta128_crate.CrateHome\` displays a low-clutter six-card
  start page: Samples A/B/C, Drums, Synth+Banks, Projects, Record, Device.
- The Drums card navigates to the **existing proven Beta1.2.7
  Bank Transfer → Drum Samples page**, Synth+Banks to the existing DX7
  physical bank transfer, rather than creating duplicate senders.
- Classic \`bboy_crate.CrateHome\` remains unmodified and is created
  **only if** Advanced / Legacy Tools is opened. Old FM791/803/804
  rehearsals remain available by deliberate choice but are absent
  from the normal startup/home screen.
- \`bboy_beta128_theme.apply(root)\` updates ordinary ttk panels, tabs,
  buttons, text and inputs across the app without changing runtime
  transport functions. It is an initial theme pass, not the final
  full-app redesign.
- \`scripts/install_beta128a_dusty_crate_companion.py\` clones the
  existing installed **complete Beta1.2.7 FM816.app** into
  **B-Boy Companion Beta 1.2.8A Dusty Crate FM816.app** with a distinct
  bundle id. Original 1.2.7 untouched. It changes only the main
  \`CrateHome\` import and introduces new Crate and theme modules.
- Installer \`verify\` compares **every unmodified regular file**
  inside the source Companion runtime byte-for-byte with the clone,
  including A/B/C, DX7+Bass, 16-drum and receipt machinery, projects,
  WAV/recording, USB, storage, firmware and legacy/recovery modules.

All current FM816 firmware bytes, A/B/C or DX7 banks, project files,
physical drum receipts and sector backups remain untouched.
Multi-sector drum rewrites are still not power-loss atomic.

## Mac check / separate first visual installation

Run only once GitHub tests for the exact commit are green:

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v
python3 scripts/install_beta128a_dusty_crate_companion.py --check
python3 scripts/install_beta128a_dusty_crate_companion.py --install
python3 scripts/install_beta128a_dusty_crate_companion.py --check
open "$HOME/Applications/B-Boy Companion Beta 1.2.8A Dusty Crate FM816.app"
\`\`\`

This installs only a separate local Mac app. NO USB, MIDI, NOR erase,
firmware flash or M-UPGRADE. When opened, inspect navigation via
Home → Drums, Synth+Banks, Samples, Record, Projects and Device; also
open Advanced/Legacy once to check access. **Do not perform a physical
transfer during the first visual inspection.**

Next releases consolidate duplicate top-level/nested routes and
progress/status while keeping the one proven transfer implementation.
The full visual rework and on-device motif treatment come later,
after functional tests, existing resource analysis and owner feedback.
