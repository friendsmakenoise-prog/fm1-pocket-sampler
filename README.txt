FM-1_779 post-link RAM/resource audit helper

This does NOT change firmware or compiled files; it only runs JieLi's objdump
against your existing generated ELF, validates the exact firmware SHA256,
reopens FWSC with the existing strict parser, and writes a resource report.

Run these four Terminal commands:

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta880_Linked_Resource_Audit.zip
python3 -m py_compile ./scripts/report-beta880-linked-resources.py
python3 ./scripts/report-beta880-linked-resources.py

Upload hardware/ac791n/build/Beta880_Linked_Resources.txt.
DO NOT FLASH BASED ON THIS HELPER ALONE; await combined audit signoff.
