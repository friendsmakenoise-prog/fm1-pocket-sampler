# FM-1_792 / Stage AF — Verified duplicate factory voice data

The previous app space report verified 565,168 B app, 16,396 B free, and only
12 B above the protected 16,384 B reserve. Avoid blind marker stripping.

This candidate removes a *different* kind of duplication: `BB46_FACTORY_VCED`
contains eight 155-byte fallback patches. The full source's normal factory
bank, `BB54_PACKED`, already contains those eight patches at factory IDs
`0,1,2,3,32,33,34,35` (curated slots `0,1,2,3,16,17,18,19`).

The Stage AF test reconstructs all 155 VCED bytes from each of those eight
128-byte VMEM entries by exactly following `bb54_voice_data()`'s bit unpacking.
It checks byte equality for all 1,240 bytes and refuses a different source
SHA. This is not a guess based on matching preset titles.

The prior engineering fallback IDs remain 128..135, and the fallback display
label `ENGINEERING` remains determined by the originally requested preset ID.
Normal curated IDs and bank contents are unchanged. Because the legacy fallback
now shares the normal scratch decoder, the returned pointer is valid until
its next use; this is already the established convention for normal factory
voices. Device testing after independent build audit is still needed.

The actual app saving is NOT guaranteed to equal 1,240 bytes, because the
replacement lookup and compiler alignment consume bytes. The JieLi linker
must measure the net result and keep the original 16 KiB reserve enforced.

Storage note: no new physical project/audio flash windows are allowed by this
change. Historicial blank bytes in the OEM VM remain no ownership proof.
