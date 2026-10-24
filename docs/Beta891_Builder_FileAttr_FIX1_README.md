# Beta 8.9.1 FM-1_783 — nested builder file-attribute fix 1

**Review-only source/build diagnostic.** No firmware firmware images, no sample swaps, no NOR/VM writes, no USB/device operations.

## Failure corrected

`build_beta882_tail_tune.py` creates its review archive using `Path(ctrl.__file__)`. Beta 8.9.1's wrapper passes a `types.SimpleNamespace` in place of the original control module, but previously omitted `__file__`, raising `AttributeError: 'types.SimpleNamespace' object has no attribute '__file__'` *after* part of the inherited build had run.

The source proxy now exposes the real, readable path of `beta891_home_save_controls.py`. This is the only builder change; existing source hashes, reverse-transform checks, inherited linker/preflight gates and fail-closed cleanup remain intact. The source patch and FM-1_782 Stage D FX extension are unchanged.

## Patch and rebuild

Requires previously extracted `FM1_BBoy_Beta891_FM783_HomeSave_Source_Patch.zip`, and the earlier Beta 8.9 FIX1 builder already in the repository.

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta891_FM783_Builder_FileAttr_FIX1.zip
python3 -m unittest discover -s tests -p 'test_beta891_*.py' -v
bash ./scripts/build-beta891-home-save-macos.sh
```

Test includes reproducing the `Path(ctrl.__file__)` packaging expression. The full JieLi firmware compilation, RAM measurement and physical device operation cannot be performed in the offline test environment.

When finished, upload `hardware/ac791n/build/Beta891_HomeSave_Review_Bundle.zip`.

**Do not install FM-1_783 before independent firmware and linked-ELF audit.** Keep hardware-tested FM-1_781 installed.
