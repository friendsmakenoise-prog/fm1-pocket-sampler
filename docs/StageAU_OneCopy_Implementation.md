# Stage AU — One-copy A/B/C integration

This is the **one-copy replacement** architecture agreed with the FM-1 owner. It supersedes any earlier plan to keep permanent on-device original sample banks. The Mac Companion vault stores previous audio, backup projects and libraries.

## Current progress

- Read-only firmware **FM-1_798** source removes all three original sample arrays from the application and routes playback to three independently CRC-validated flash slots. It leaves a 16 KiB application/config margin before the first slot, as a **hard link-time fail** if not possible.
- The release packager reconstructs the full encrypted physical flash from authenticated FM-1_793, preserving factory boot, UFW auxiliary members and manufacturer VM descriptor. It physically packages one copy per sound, not additional fallback copies.
- A separately compiled and tested `bbau_onecopy_tx` C module handles all three slot transactions in host simulation, with old playback invalidated **before the first erase**. It is not connected to any real flash driver in FM-1_798.
- `bboy_onecopy_bank.py` builds or checks local 57-sector sound-bank images from a Companion vault, without device access.
- Firmware BBX1 `0x16` / `0x17` remain read-only, and their writing permission is **always locked**. The hardware's known-good FM-1_793 remains untouched.

## Flash geometry (not hardware-certified)

| Slot | Sector region | Audio payload | Bytes/sectors |
| --- | --- | --- | --- |
| B | `0x5A000`–`0x6CFFF` | starts `0x5A400` | 77,824 / 19 |
| C | `0x6D000`–`0x7FFFF` | starts `0x6D400` | 77,824 / 19 |
| A | `0x80000`–`0x92FFF` | starts `0x80400` | 77,824 / 19 |

Each 1,024-byte header contains `BMA1` magic, format version, audio byte count, CRC32, and sample rate. The original `0x93000..0xE8FFF` manufacturer VM range is protected. Unlike a double-buffer scheme, a power interruption may leave the **chosen** sample unusable; other samples should remain intact. Companion will eventually restore it, and the boot validator refuses partial audio.

## Remaining critical blockers

1. **FM-1_795 failed to boot:** the altered JLFS/app-area layout, configuration relocation, or startup flash access could be responsible. A CRC-valid FM-1_798 is not proof of a booting FM-1_798.
2. **Updater ownership and preservation:** current OTA preservation semantics of `0x5A000..0x92FFF` are not proven. Never write these addresses on the FM-1_793 firmware.
3. **Device backup authority:** a staged Companion archive is not proof of an on-device project snapshot. Before live destructive phrase swaps, read back current audio and project metadata and authenticate the archive. Honor the UI choices Back Up & Replace / Replace Anyway / Cancel, with blank-project gating initially. Never derive this authority from a USB packet alone.
4. **Device transaction bridge:** the native three-slot C transaction code is deliberately not linked to physical erase/program callbacks or the current A-only BBX1 dispatcher. Finish that integration only after hardware ownership, blank-project/transport gates and user approval are established.
5. **Memory reserve:** the local toolchain must actually prove the 16 KiB guard. Do not reduce reserve silently to make the build pass.

## Future evolution

For the initial working implementation, use fixed 5.33 s A/B/C slots; once stable, use a flexible shared sample pool. Drum-pad replacement should keep notes/patterns intact and require no backup prompt. FM `.syx` and bass banks are stored and selected via Companion, but don't claim hardware bank replacement from an offline vault. Focus on functionality, not visual redesign.
