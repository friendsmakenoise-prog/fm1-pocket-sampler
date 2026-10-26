FM-1_785 / Beta897 Lean50 — Mac Launcher FIX1

The previous scripts/build-beta897-lean50-macos.sh did not provide the
three required reference arguments. This package replaces ONLY that launcher.
It does not modify firmware source, FM-1 version, preset choices, NOR, or USB.

Terminal, four commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_FM785_Lean50_Launcher_FIX1.zip
  bash ./scripts/build-beta897-lean50-macos.sh
  ls -lh hardware/ac791n/build/Beta897_FM785_Lean50_Review_Bundle.zip

Original pinned files are expected at the usual Mac repo paths. The
FM1_STOCK_V15, FM1_BBOY_998, FM1_BBOY_999 overrides are supported.

NO INSTALL AUTHORISED from an unreviewed firmware bundle.
