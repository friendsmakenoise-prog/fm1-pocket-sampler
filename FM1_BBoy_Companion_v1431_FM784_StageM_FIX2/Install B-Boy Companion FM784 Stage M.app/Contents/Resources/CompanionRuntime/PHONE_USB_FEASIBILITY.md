B-BOY EDITION — PHONE AND FLIGHT WORKFLOW DESIGN (not implemented)
====================================================================
1. Known facts: M-VAVE FM-1 supports class-compliant USB MIDI and is the
   USB device; the connected iPhone/Android is the host. The only verified
   B-Boy USB custom commands are identification/diagnostics. Current B-Boy
   firmware FM-1_995 cannot receive USB audio streams or upload PCM samples.
2. Two possible paths:
   A) Mobile Companion app: Files/import, voice recording, trim, audition,
      offline storage of sample bank & project -> after firmware adds a
      verified, authenticated/confirmed, recoverable sample-transfer path,
      use chunked USB-MIDI SysEx to send sample payload to device.
   B) USB Audio Class 1 playback endpoint (phone sends audio to FM-1):
      a separate firmware research task requiring USB endpoint budget,
      rate conversion, buffering, audio path, record controls and an owned
      storage destination. Existing third-party firmware implements audio
      input into the PHONE/PC FROM FM-1 (reverse direction), not proof of B.
3. Practical near-term: use phone to play/write/import owned audio files,
   work with a mobile offline sampler, or import them into Companion on Mac.
   No supported one-cable phone->FM-1 sample capture exists in B-Boy today.
4. Phone power/cable: USB-C data cable, host-mode enumeration and power draw
   require a physical phone-specific test; some setups need a powered hub.
   iPhone/Android audio routing and SysEx permissions differ across apps.
5. Streaming subscriptions: Spotify offline caches are not general audio
   files; its agreements restrict extraction/recording/ripping content.
   Sample transfer should support user's own recordings, cleared/licensed
   sounds or other audio the user has permission to sample. No DRM bypass.
6. Safety: no new flash writes or erases while stock VM ownership remains
   unresolved, and no sample uploads before atomicity/recovery verified.
7. Target long-flight sequence:
   Save authorised audio clips to phone before travel; airplane mode;
   Mobile Companion import or record -> chop and preview -> bank library;
   when a verified hardware transfer method exists, connect phone via USB
   and send to FM-1, then confirm readback and project identity.

Sources researched on 2026-10-14:
- https://www.cuvave.com/product?id=fm-1
- https://github.com/isod89/sloop-fm1/blob/main/GUIDE.md
- https://www.spotify.com/us/legal/user-guidelines/
- https://support.apple.com/en-gb/105099
