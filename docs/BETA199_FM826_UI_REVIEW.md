# B199 / FM826 UI pilot — review only

First concrete UI pass from the exact audited B197/FM825 native ZIP, not a rollback. Original mint/coral slanted block-letter B-BOY wordmark drops from above to centre in eight timed steps over ~0.88 s, then holds until ~3 s total. Short original synthesized bell (1175 Hz plus quiet harmonic, ~6 ms attack, ~250 ms total); respects physical master level. Input skips the visual and remaining chime without consuming existing input. Existing recovery entry runs first; normal service loop remains active; OTA cancels splash. No new framebuffer, sample data, NOR allocation or transfer protocol. Compact five-row Home retains same selection order and original status/battery footer. Other pages unchanged. Hardware timing, visual/audio quality and resource deltas unverified.

Run from repo:
```sh
python3 -m unittest discover -s tests/beta124 -p 'test_beta199*.py' -q
python3 scripts/beta199_fm826_ui_review.py --source-only
python3 scripts/beta199_fm826_ui_review.py --link-review
```

Default input is exact B197 ZIP pinned by B198; optionally pass --native /path/to/original.zip. Native link also uses retained B138/FM816 provenance, inherited B197 source guards, generated DX7 validator and JieLi toolchain. Return Beta199_FM826_UI_Native_REVIEW_ONLY_DO_NOT_FLASH.zip or any STOP. Review actual ELF/fast code, bank gap, RAM, services, audio/LED behaviour before packaging. No FWSC, no device access. FM825 and Web 0.3.4 remain installed; add FM826 Companion compatibility only at packaging stage.
