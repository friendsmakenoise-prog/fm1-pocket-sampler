Stage BH FIX2 — actual JieLi compile errors after FIX1

1. Load the proven FM-1_804 project journal constants before the Stage BH #if guard.
2. Namespace private in_region/rd/er/wr for the Stage BF textual include ONLY.
   The original Stage BF and Stage BE journal engine files are NOT edited.
3. Add a small host C syntax test of the actual combined inclusion order,
   before invoking the Mac-only pi32v2 cross-link.

No flashable firmware is generated. NOR sample erases/programs, user confirmation
and activation remain disabled. FM-1_804 is untouched.

Commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageBH_Compile_FIX2.zip
bash scripts/run-stagebh-macos.sh
cat hardware/ac791n/build/stagebh_bridge/StageBH_Link_Report.json
