# Beta169 — Distinct FM822 audio profiling firmware, REVIEW ONLY / DO NOT FLASH

**17 November 2026. Physically working version remains FM821.** Owner Mac Beta167 source, ELF and native application compiled successfully; independent source+ELF+native ZIP review **86/86 PASS**. The current task is to stage a **separate** binary review candidate for a later *explicitly authorised* diagnostic hardware trial, without altering physical sound/project banks.

## Exact provenance and reviewed physical firmware

Known good FM821 B165 FWSC: SHA256
`3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2`, 699,956 bytes. This is the installed full Companion 1.3.11's bundled firmware, not a guessed stock image. Its B164 native app SHA `23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d`, 345,904 bytes.

Owner Mac-generated Beta167 native application SHA `65cf959cc45003ead07b43fae33be56d52475279abdbac1750db2aa23572f442`, 346,700 bytes, source C SHA `239da18b979311baa75464ccea4df1a6250fd8b0d0b68850fb5ec02abf18fa0c`, native ELF SHA `dbfab4c00972359c80e085098677f49d9fa111db4ef4ba585f4d5bf1b958baf9`. Original JieLi machine 0xF1 ELF .text 335648, .ram_text 10572, .data 480, .bss 87024, with byte-for-byte ELF load content matching native app, Timer5/input in .ram_text and synth audio renderer in .text.

## Full review-only FM822 FWSC produced independently

Expected FM822 candidate SHA256:

    7752e9d50bd9ada1bd417c2276879216ddbd16590e7cdca834a210671a190793

FWSC length **699,956 bytes**, product identity `FM-1_822`, `FM-1_994` native placeholders retagged exactly twice, app 346,700B, **5,268B** before BBD1, reported static RAM free 10,800B.

Result produced by offline parent-only construction, verified by a second full parse/decrypt, both JLFS CRC16 header and data fields, exact remaining UFW geometry, all seven other members byte-identical, every original decrypted byte outside native app `[0x4120, 0x5A000)` and 8 JLFS CRC header bytes unchanged. Original 16-pad BBD1 `[0x5A000,0x92000)` SHA256:

    93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db

Original boot, CFG, VM, project/data and drum/ABC/DX7 sound member contents remain unchanged **inside this image**. Manufacturer M-UPGRADE's actual physical erase/preservation behaviour is NOT established by this byte audit. This separate identity will also be rejected by existing **FM821-only** Companion 1.3.11 live senders. Do not deploy this instrumented firmware before appropriate companion/backup/rollback and specific owner's consent.

Generated review ZIP:

    Beta169_FM822_Audio_Profiler_REVIEW_ONLY_DO_NOT_FLASH.zip

SHA256:

    bdf09ef0d964eacb6ed59c8b630524e80eae997daecbb76bdbe52bea57134394

The ZIP includes only `FM822_Beta169_Audio_Phase_Profiler_REVIEW_ONLY_DO_NOT_FLASH.fwsc` plus a JSON review manifest. It is strictly an inspection artifact, **not a request to install**.

## Owner Mac reproducibility and fail-closed gates (NO DEVICE CONNECTION)

Repo script `scripts/beta169_fm822_audio_profiler_review_package.py` regenerates the exact FWSC from the authenticated B165 FM821 parent (inside installed full Companion 1.3.11 or its B165 ignored build) and exact owner-linked B167 C+ELF+native+receipt from its existing ignored content-addressed directory; refuses any changed SHA or unexpected NOR memory geometry. The candidate FWSC must match exact above SHA or STOP. Does not run firmware updater or open MIDI.

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm822-b169-audio-profiler-fwsc-review

    python3 -m unittest discover -s tests/beta124 \
       -p 'test_beta169_fm822_profiler_review_package.py' -q && \
    python3 scripts/beta169_fm822_audio_profiler_review_package.py --package-review-only

If the parent firmware is absent, use `--parent-fwsc` with the **exact** FM821 1.3.11 copied firmware (SHA pinned above), not another .fwsc. If the branch exists locally, git switch and pull --ff-only. Never clean ignored 821 source, Mac linked code or backup user data.

## Diagnostic semantics and future trial gate

On a separately authorised FM822 diagnostic trial, the existing Synth Performance screen will show `S0000 M0000 L000` replacing the low-priority guidance row, keeping VPEK/HPEK/FMUS. S is max aggregate FM oscillator/control time of four 64-frame blocks, M max remaining sample/mix/FX time, L count of render calls >=5805us since reset. These are **not directly DMA underruns** and S+M max values may arise on different buffers; instrumentation itself raises overhead and is not a performance fix.

**Do not flash FM822 at this stage.** Preserve owner's physical FM821 and complete Companion 1.3.11; the user just finished a long sample restoration and should not have to repeat it casually. First assess full FM822 Companion compatibility/recovery, original project/sound backups, and how manufacturer M-UPGRADE treats live sound storage. A hardware diagnostic test needs specific owner permission for the exact pinned FWSC and a short controlled measurement plan followed by returning to the known-working FM821 image if necessary.

Separate one-gesture restore protocol B168 PR #36 is still pure review-only; never treat its host model as actual firmware support. The performance bottleneck is not yet identified until real S/M/L measurements are obtained.
