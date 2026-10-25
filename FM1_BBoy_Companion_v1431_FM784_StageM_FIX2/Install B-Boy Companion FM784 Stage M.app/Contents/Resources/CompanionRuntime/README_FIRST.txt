B-BOY COMPANION v0.12.3 FOR MAC
================================
Double-click the B-Boy Companion.app in this folder (Finder, no Terminal).
Go to Record Input / Loopback, click Set Up Audio Support, and allow the
Python-compatible packages to download. You MUST close and reopen Companion
after successful verification. Then Refresh inputs. If EVO 4 does not appear,
select Copy Diagnostics and share the details.

FIX: user's Python 3.13 is x86_64 but their global NumPy 2.5.4 is arm64.
The installer obtains a matching binary NumPy + sounddevice + cffi bundle
for the EXACT Python currently running, verifies in isolated Python -I -S,
then switches only Companion's private dependency folder.
No global installs, no system Python modifications, no firmware changes.

Other tabs: A/B/C Sampler (offline preparation), 16-Drum Kit,
Sample Storage (non-writable candidate), USB Connection (read-only).
Automatic firmware upload remains disabled pending independent safety work.
