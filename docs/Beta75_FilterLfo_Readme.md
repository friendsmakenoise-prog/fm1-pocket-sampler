# Beta 7.5 / FM-1_757 — first audible FX — REVIEW ONLY

This ZIP patches the **exact audited FM-1_756** generated C source. It does not contain a flashable build.

- The six mixer filter faders now act as audible per-bus **one-pole LP/HP inserts** (not resonant).
- FILT -100 darkest LP; FILT 0 bypass; FILT +100 strongest HP. 21 precomputed coefficients for each filter family, no floating point DSP.
- **LFO A / B → filter modulation for FM and BASS only (first stage)**. Open LFO, press LFO again for ROUTE, use ALG for source A/B, K3 FM FILTER and K4 BASS FILTER. Existing rate/shape/depth on LFO EDIT still control modulation; existing K1/K2 FM/Bass volume remain.
- Other four mixer filters use their manual filter faders. FX1 Delay, FX2 Crusher, Compression, Duck, Beat Repeat remain UI-only.
- Previous PLAY/REC/STEP/ARP, project sync, sample banks, beat repeat and mute key routing unchanged. Effect settings are **not yet persisted** in Companion project snapshots.
- Review build only; compile on your Mac, upload `hardware/ac791n/build/Beta75_FilterLfo_Review_Bundle.zip` for independent binary/resource audit **before flashing**.
- Keep **FM-1_756** and Companion **v0.14.7** installed. v0.14.7 does not know FM-1_757 yet: update Companion after firmware audit, before flashing.

## Four terminal commands

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta75_FilterLfo_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta75*.py' -v
bash ./scripts/build-beta75-filter-lfo-macos.sh
```

A successful compile generates `hardware/ac791n/build/Beta75_FilterLfo_Review_Bundle.zip`.
The inherited JieLi toolchain, pinned stock firmware, FM-1_998 and FM-1_999 reference packages are required as in Beta 7.4.1.
