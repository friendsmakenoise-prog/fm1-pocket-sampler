B-BOY COMPANION v0.12.4 — 5-SECOND EVO ALL-CHANNEL SIGNAL DIAGNOSTIC

This test reads every channel independently and reports actual peak/RMS. It never writes audio to disk, controls the interface or changes FM-1 firmware.

INSTRUCTIONS
1. Unzip. Double-click B-Boy Companion.app.
2. Select Record Input / Loopback, then select EVO 4 in Input device.
3. Select Test All Input Channels (5s), and play a steady audio source routed to the EVO.
4. Choose Copy Channel Report and send the whole report.

This is a diagnostic, NOT a macOS permission-bypass or native-app rebuild.
The user already verified QuickTime captures the EVO loopback successfully. No further EVO routing changes requested.
If all Companion channels are silent, investigate Companion/Python microphone TCC authorisation or PortAudio capture routing, and prioritise building a native macOS audio-permission-aware application.
If QuickTime also records silence, verify physical EVO capture and EVO Control routing.

The existing audio support, USB, sampler, drum kit and sample-bank functions remain unchanged.
