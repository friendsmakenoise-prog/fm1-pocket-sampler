"""Patch the COMPLETE Companion Bank Transfer tab with guarded A+B+C restore.

This only edits a cloned Mac app's Bank Transfer UI module; the existing
A/B/C editor, DX7+Bass transfer, Drum Kit, project/FX interfaces and
all other full app features are left intact. No firmware/device access.
"""
from __future__ import annotations
import ast

MARKER="BBOY_ABC_BATCH_RESTORE_V1"

class Stop(RuntimeError):
    pass

def inject_exact(src,needle,replacement,label):
    if src.count(needle)!=1:
        raise Stop("STOP ABC Companion UI injection: expected ONE "+label+
                   ", found "+str(src.count(needle)))
    return src.replace(needle,replacement)

def patch_tab(original):
    """Require known full Bank Transfer structure, preserve all old methods."""
    if MARKER in original:
        ast.parse(original,filename="bboy_beta120_banks.py")
        return original
    required=("class BankTransferTab:", "def send_sample(self):",
              "def recover_sample(self):", "def send_dx7(self):",
              "def _confirm_at_device(self):",
              "def _run_job(self,", "def _poll(self):",
              "self._busy_buttons = []")
    if any(item not in original for item in required) or (
        "bass_ui.attach(self, dx)" not in original or
        "drum_ui.attach(self, drums)" not in original):
        raise Stop("STOP ABC Companion UI injection: not the COMPLETE FM814 Companion")
    text=inject_exact(original,
        "import bboy_usb\n",
        "import bboy_usb\n"
        "import bboy_beta124_abc_batch_restore as abc_batch\n",
        "host imports")
    text=inject_exact(text,
        "        self._busy_buttons = []\n",
        "        self._busy_buttons = []\n"
        "        self.abc_batch_folder = tk.StringVar(value='No A/B/C snapshot folder selected')\n"
        "        self.abc_batch_active_slot = None\n",
        "busy-button initialization")
    anchor="        ttk.Label(dx, text='DX7 bank / physical NOR', style='Title.TLabel').pack(anchor='w')\n"
    controls=(
        "        # "+MARKER+"\n"
        "        batch = ttk.LabelFrame(abc, text='Restore A+B+C from one backup folder', padding=10)\n"
        "        batch.pack(fill='x', pady=(15, 8))\n"
        "        ttk.Label(batch, text='Choose a physically double-read A/B/C snapshot. '\n"
        "                  'One action performs THREE guarded transfers; each still needs '\n"
        "                  'HOME+SELECT and a byte-exact NOR readback.',\n"
        "                  wraplength=790).pack(anchor='w', pady=(0, 8))\n"
        "        ttk.Button(batch, text='Choose verified A/B/C backup folder…',\n"
        "                   command=self.choose_abc_batch_archive).pack(anchor='w')\n"
        "        ttk.Label(batch, textvariable=self.abc_batch_folder,\n"
        "                  wraplength=790).pack(anchor='w', pady=(5, 8))\n"
        "        self.abc_batch_button = ttk.Button(batch, text='Restore A + B + C (3 guarded transfers)',\n"
        "                    command=self.restore_abc_batch_archive)\n"
        "        self.abc_batch_button.pack(anchor='w')\n"
        "        self._busy_buttons.append(self.abc_batch_button)\n"
        "\n"
    )
    text=inject_exact(text,anchor,controls+anchor,"DX7 section following original A/B/C controls")
    callbacks=(
        "    def choose_abc_batch_archive(self):\n"
        "        if self.running:\n"
        "            return\n"
        "        folder = filedialog.askdirectory(title='Choose physical A/B/C NOR backup folder')\n"
        "        if not folder:\n"
        "            return\n"
        "        try:\n"
        "            record = abc_batch.verify_archive(Path(folder))\n"
        "            self.abc_batch_folder.set(folder)\n"
        "            self.status.set('PASS OFFLINE: verified A/B/C double-read snapshot from '\n"
        "                            + record['backup_firmware'] + '. No MIDI/NOR writes.')\n"
        "        except Exception as exc:\n"
        "            messagebox.showerror('A/B/C archive invalid', str(exc))\n"
        "\n"
        "    def restore_abc_batch_archive(self):\n"
        "        if self.running:\n"
        "            return\n"
        "        folder = Path(self.abc_batch_folder.get()).expanduser()\n"
        "        try:\n"
        "            abc_batch.verify_archive(folder)\n"
        "            port = self._selected_port()\n"
        "        except Exception as exc:\n"
        "            messagebox.showerror('A/B/C batch not ready', str(exc))\n"
        "            return\n"
        "        if not messagebox.askyesno('Restore A+B+C from verified archive?',\n"
        "                'This writes Sample A, then B, then C to physical NOR.\\n'\n"
        "                'Every slot has its OWN physical HOME+SELECT confirmation, '\n"
        "                'VERIFY/COMMIT and byte-exact readback.\\n'\n"
        "                'The operation is NOT atomic. If one slot fails, the next '\n"
        "                'slots will NOT be written. The DX7/Bass bank and custom '\n"
        "                'drums are not part of this restore.\\n\\nContinue?'):\n"
        "            return\n"
        "        phrase = abc_batch.PHRASE\n"
        "        typed = simpledialog.askstring('Confirm three separate NOR writes',\n"
        "                   'Type exactly:\\n' + phrase, parent=self.root)\n"
        "        if typed != phrase:\n"
        "            return\n"
        "        def work():\n"
        "            def confirm(slot):\n"
        "                self.abc_batch_active_slot = slot\n"
        "                return self._confirm_at_device()\n"
        "            def verified(slot,receipt):\n"
        "                self.events.put(('progress',\n"
        "                   ('Sample ' + slot + ' PHYSICAL NOR READBACK VERIFIED',\n"
        "                    len('ABC'[:'ABC'.index(slot)+1]),3)))\n"
        "            try:\n"
        "                return abc_batch.restore_three(folder, port, typed,\n"
        "                    confirm=confirm, progress=self._progress,\n"
        "                    on_verified=verified)\n"
        "            finally:\n"
        "                self.abc_batch_active_slot = None\n"
        "        self._run_job('Restoring A+B+C from verified backup', work)\n"
        "\n"
    )
    text=inject_exact(text,"    def refresh_ports(self):\n",
                      callbacks+"    def refresh_ports(self):\n",
                      "port refresh method")
    popup=(
        "                        answer.append(messagebox.askokcancel('Confirm on the physical FM-1',\n"
    )
    fixed=(
        "                        batch_slot = getattr(self, 'abc_batch_active_slot', None)\n"
        "                        prompt_title = ('Restore Sample ' + batch_slot + ' on physical FM-1'\n"
        "                                        if batch_slot else 'Confirm on the physical FM-1')\n"
        "                        answer.append(messagebox.askokcancel(prompt_title,\n"
    )
    text=inject_exact(text,popup,fixed,"physical HOME+SELECT confirmation popup")
    ast.parse(text,filename="bboy_beta120_banks.py")
    return text
