# B-Boy FM-1 — preliminary copyright and licensing inventory

**Reviewed 19 December 2026 · draft, not legal clearance.** Evidence is from the public `main` tree (1,799 entries, SHA `b002d53`), existing project notices and published upstream licensing terms. This inventory is intentionally incomplete: it has **not** audited every source contribution, binary payload, Git commit, sample recording or third-party package. Do not treat this as legal advice or release approval.

## Rights map

| Area | Evidence | License / question | Preliminary status |
| --- | --- | --- | --- |
| B-Boy-original desktop, Companion, UI, integration work | Own repo, many contributors and generated/translated code passages possible; no root `LICENSE` | Confirm authorship, any employer assignments and third-party contributions, then select distribution license consistent with linked dependencies | **Needs provenance/owner decision** |
| SLOOP-derived hardware/HAL/OTA | `hardware/ac791n/LICENSING.md` pins `isod89/sloop-fm1@d691ba7...`, explicitly states GPL-3.0-only; upstream has GPLv3 LICENSE | Include GPLv3 notices and corresponding source/build scripts for distributed covered images; assess full image derivative/linkage boundary | **Licensed with conditions; review binary compliance** |
| DX7/MSFA synthesis implementation | `third_party/msfa/COPYING`, `NOTICE.md`, `hardware/ac791n/beta3/MSFA_PROVENANCE.md` | Apache-2.0 text, copyright notices, modifications and attribution | **Licensed with conditions; track adapted source and notices** |
| JieLi toolchain and SDK files | Local build tools and vendor runtime; inspect provenance and permitted redistribution for each packaged object | Compiler tools and any proprietary SDK files do **not** automatically gain an open licence merely because built into project | **Separate review before packaging** |
| M-VAVE FM1 Open | Official `m-vave/fm1_open/LICENSE.md`, `THIRD_PARTY.md`: its company-owned APP GPLv3 + SDK linking exception; listed engine SDK binaries have device-scoped royalty-free permission and accompanying conditions | **Not automatically transferable** to B-Boy's older SLOOP-derived code/firmware; check exactly which components are used, their grant and exception scope | **Potential future upstream/SDK strategy** |
| Stock factory firmware / recovery images | Public `main` has `hardware/ac791n/reference/FM-1.fwsc`, `FM793_verified_image.fwsc`, `FM803_authenticated_playable.fwsc`, plus baseline/example and bundled earlier `.fwsc` files | Determine each image's owner and whether its contents are permissible to redistribute; project's licensing doc says official original input is *not* redistributed, yet it is tracked publicly | **Priority verification before expanded publicity** |
| WAV content and patch banks | Public `main`: 16 prototype drum WAVs and A/B/C sampler WAVs; other encoded sound/voice banks may exist | Confirm all audio is original, correctly licensed, or supplied with permission permitting redistribution and reuse; do not assume sounds are free because MIDI/samples are common | **Unverified audio provenance** |
| Companion dependencies and UI assets | Python/macOS native bridge, web source, embedded runtime / packaged .app, potential JS libraries and font/icon/image resources | Inventory dependencies/embedded assets by exact version and each licence's attribution/distribution clauses | **Unverified packaged dependencies** |
| B-Boy name and branding | Public repo and references to M-VAVE/DX7 | Describe compatibility truthfully, avoid implying manufacturer endorsement; separately review third-party logos and third-party character artwork | **Branding review needed** |

## Immediate actions (do not release binaries yet)

1. **Record provenance** for all tracked and previously published `.fwsc` images, including stock versus B-Boy-built contents. Determine if any upstream grant actually covers the distributed binary; preserve private recovery copies.
2. Assess existing Git history as well as current files: deleting binaries from a later commit does *not* remove historical objects. Follow an agreed legal/repository remediation process if any redistribution is not authorised.
3. Catalogue the complete set of source licenses and exact upstream commits. Keep SLOOP GPLv3 and Google MSFA/Dexed Apache-2.0 notices intact. Verify JieLi toolchain licensing separately.
4. Identify author/ownership and licensing of each included WAV, DX7 voice bank, font, image and desktop application resource. Replace uncertain media with newly created, explicitly licensed equivalents.
5. Decide an appropriate license boundary: the hardware image incorporating SLOOP GPLv3 must meet its terms; a separately authored Companion might support different terms if legally separable. M-VAVE's FM1 Open exception is restricted to covered APP code and cannot be presumed to extend to B-Boy.
6. Prepare an exact-source public release manifest, component notices and reproducible build/install scripts. Obtain legal review for proprietary linked firmware and distribution of any third-party binary before enabling downloadable firmware.
7. Publish the approved root LICENSE/THIRD_PARTY at the proper scope(s), retain copyright notices, and document how community contributors grant permission to integrate contributions.

## Permissions request rule of thumb

**No individual approval normally needed** for correctly attributed and compliant use under existing Apache-2.0/GPLv3 grants. **Written permission or alternative implementation may be needed** for proprietary vendor firmware, unlicensed code, unauthorised factory assets/samples, and any licence-incompatible combinations. GPLv3 does not automatically give permission to redistribute a distinct proprietary component.

If an external owner must be contacted, identify exact file/version, use case, public source and binary distribution, commercial/noncommercial scope, and whether modification is allowed; ask for a written grant identifying what is covered. Keep replies and licence documents in a private rights register, and publish relevant notices when appropriate.

## Sources

- B-Boy hardware licensing note: `hardware/ac791n/LICENSING.md`
- B-Boy third party provenance: `third_party/msfa/NOTICE.md`, `COPYING`, `hardware/ac791n/beta3/MSFA_PROVENANCE.md`
- Official FM1 Open: https://github.com/m-vave/fm1_open/blob/main/LICENSE.md and https://github.com/m-vave/fm1_open/blob/main/THIRD_PARTY.md
- SLOOP: https://github.com/isod89/sloop-fm1
- GitHub licence guidance: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository

**Public project documentation and repository source are not a promise that all files may be copied or redistributed.**


## Specific clarification: M-VAVE V15 DX7 factory voices (19 December 2026)

The official M-VAVE [`THIRD_PARTY.md`](https://github.com/m-vave/fm1_open/blob/main/THIRD_PARTY.md) explicitly lists the **original 128-voice DX7 bank** as `app/fm_factory.inc`, extracted losslessly from the V15 recovery image licensed Apache-2.0. Its [actual source header](https://github.com/m-vave/fm1_open/blob/main/app/fm_factory.inc) identifies `SPDX-License-Identifier: Apache-2.0`, with **decoded VMEM SHA-256 `ecad0b8620f9d784d46c8da1e3c5de02c40214649ed8dec218026431046aad25`**. The repository also includes `tools/Generate-Factory-DX7.mjs` to reproduce and verify the encoded bank.

**Implication:** a B-Boy optional starter pack that reproduces *exactly this covered bank* may rely on its existing Apache-2.0 redistribution permission, including commercial and noncommercial use, **subject to** distributing the licence text, required copyright/NOTICE attribution, marking changes and avoiding any implication of M-VAVE endorsement. Verify the bytes or decoded voice parameters/ordering against the official published source before distributing. A different bank/edition/third-party preset collection or recorded factory sample set is **not** cleared by that finding.

Do **not** describe this Apache-2.0 material as legally restricted to "demo use only": that label does not create permission, and it would misstate the permissions already granted. Prefer "optional starter voices; provided under Apache-2.0" and preserve recipient rights. For any bank not covered by a confirmed grant, obtain permission or substitute original licensed data.

**Bankless firmware:** user-imported audio/patches can remain the uploader's responsibility, but not if B-Boy itself ships bundled factory assets, mirrors uploads or incorporates unauthorised source data. Check built-in fallback patches/sample bytes, default firmware banks, user-space overlays, bundled Companion resources and packaged archives separately from externally uploaded files. This does not resolve GPLv3 software linkage or proprietary SDK/image redistribution terms.
