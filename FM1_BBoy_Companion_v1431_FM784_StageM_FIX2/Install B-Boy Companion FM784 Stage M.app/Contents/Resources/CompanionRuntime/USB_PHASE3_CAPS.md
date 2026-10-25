# Companion v0.9 — FM-1 read-only capability report

Only after Beta6.9.4 (FM-1_991) has been built, independently binary audited,
and safely tested on device, press USB Connection > **Read-only storage report**.

The host sends a single `F0 7D 42 42 01 01 <nonce_lo7> <nonce_hi7> F7`.
The firmware receives only this exact 7-byte payload and forwards all others
to the existing OTA identity and update service. Firmware replies with `F0 7D
42 42 01 41 ... F7`, containing a 14-bit echoed nonce, a 7-bit checksum,
and declared geometry. This message includes no flash dump or memory read.

Fields: original boot-time JEDEC-match boolean; 3 embedded ROM sample slots;
230400 bytes of total μ-law at 14400 Hz (16s), pinned stock flash size 1MiB,
pinned VM reservation 0x97000–0xED000, and **ZERO VERIFIED/ENABLED writable
sample bytes**. Zero means unknown/not authorised, NOT physically full.

An unchanged Beta6.9.3 answers only the older identity command: the GET_CAPS
button times out harmlessly after 3 seconds. No new firmware installed by
this companion. **There is no sample-transfer button enabled.**
