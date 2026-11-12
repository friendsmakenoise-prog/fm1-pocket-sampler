"""B-BOY pad labels are descriptive only, not sound categories or keys.

Physical 01..16 and existing sequencer/MIDI mapping remain stable.
Every pad can be a snare, hi-hat or other sound, even duplicates.
Tests are host-only: NO USB, NOR write or firmware flashing.
"""
from __future__ import annotations
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import bboy_beta124_drum_bank as drums

def kit():
    return drums.Kit(
        [bytes((i+7,))*size for i,size in enumerate(drums.ORIGINAL_LENGTHS)])

class PadLabelTests(unittest.TestCase):
    def test_filename_auto_names_and_unicode_safe_device_label(self):
        self.assertEqual(drums.filename_pad_label("TR808_SNARE_02.wav"),
                         "TR808_SNARE_02")
        self.assertEqual(drums.filename_pad_label("/samples/HAT2_16bit.wav"),
                         "HAT2_16bit")
        self.assertEqual(drums.filename_pad_label("Snàré 03 🔥.wav"),
                         "Snare 03")
        self.assertEqual(drums.filename_pad_label("🔥🔥🔥.wav"),"SAMPLE")
        self.assertEqual(drums.filename_pad_label("Third Snare Extended.wav"),
                         "Third Snare Exte")
        self.assertEqual(drums.pad_display_label(" C H H  03 \n "), "C H H 03")

    def test_generic_pad_chooser_does_not_assign_types(self):
        options=drums.pad_menu_labels()
        self.assertEqual(options[0],"01  PAD 01")
        self.assertEqual(options[1],"02  PAD 02")
        self.assertEqual(options[-1],"16  PAD 16")
        self.assertNotIn("SNARE",str(options))
        self.assertNotIn("HAT",str(options))

    def test_multiple_snares_hats_no_routing_or_other_audio_modified(self):
        before=kit()
        self.assertEqual(drums.KEY_TO_VOICE[0],7)
        self.assertEqual(drums.KEY_TO_VOICE[1],6)
        self.assertEqual(drums.KEY_TO_VOICE[2],4)
        with patch.object(drums,"wav_to_ulaw",return_value=b"\xa5"*900):
            with1=before.replace_wav(1,"Snare_1.wav")
        with patch.object(drums,"wav_to_ulaw",return_value=b"\xb7"*800):
            with2=with1.replace_wav(2,"Snare_2.wav")
        with patch.object(drums,"wav_to_ulaw",return_value=b"\xc3"*700):
            with3=with2.replace_wav(3,"Snare_3.wav")
        with patch.object(drums,"wav_to_ulaw",return_value=b"\xd3"*600):
            last=with3.replace_wav(4,"HAT_OPEN.wav",name="Hat OPEN")
        with patch.object(drums,"wav_to_ulaw",return_value=b"\xe3"*500):
            last=last.replace_wav(5,"HAT_CLOSED.wav",name="Hat CLOSED")
        key_names=drums.pad_menu_labels(last)
        self.assertEqual(key_names[0],"01  Snare_1")
        self.assertEqual(key_names[1],"02  Snare_2")
        self.assertEqual(key_names[2],"03  Snare_3")
        self.assertEqual(key_names[3],"04  Hat OPEN")
        self.assertEqual(key_names[4],"05  Hat CLOSED")
        for physical_key in range(6,17):
            voice=drums.KEY_TO_VOICE[physical_key-1]
            self.assertEqual(last.samples[voice],before.samples[voice])
            self.assertEqual(last.names[voice],before.names[voice])
        rebuilt=drums.image_from_kit(last)
        inspected=drums.inspect_image(rebuilt)
        for key in range(1,6):
            voice=drums.KEY_TO_VOICE[key-1]
            self.assertEqual(inspected["pads"][voice]["name"],last.names[voice])
            self.assertEqual(drums.KEY_TO_VOICE[key-1],voice)

    def test_duplicate_sound_labels_and_generic_names_are_allowed(self):
        original=kit()
        duplicated=original.replace_key(2,b"\x88"*750,"SNARE")
        duplicated=duplicated.replace_key(3,b"\x89"*700,"SNARE")
        duplicated=duplicated.replace_key(12,b"\x90"*600,"SNARE")
        self.assertEqual(drums.pad_menu_labels(duplicated)[1],"02  SNARE")
        self.assertEqual(drums.pad_menu_labels(duplicated)[2],"03  SNARE")
        self.assertEqual(drums.pad_menu_labels(duplicated)[11],"12  SNARE")
        self.assertEqual(len(set(drums.KEY_TO_VOICE)),16)
        image=drums.image_from_kit(duplicated)
        self.assertEqual(drums.inspect_image(image)["pads"][drums.KEY_TO_VOICE[11]]["name"],
                         "SNARE")

    def test_existing_fm816_writer_and_pad_ui_remain_separate(self):
        ui=(ROOT/"companion/bboy_beta127_drum_ui.py").read_text()
        flow=(ROOT/"companion/bboy_beta127_workflow.py").read_text()
        c=(ROOT/"hardware/ac791n/project/beta133_logical_sound_abi_v1.h").read_text()
        self.assertIn('tab.b127_label.set(drums.filename_pad_label(path))',ui)
        self.assertIn("Each pad is a numbered sound slot",ui)
        self.assertIn("name=label",ui)
        self.assertIn("name=name",flow)
        self.assertIn("physical_key",c)
        self.assertIn("uint8_t label[12];",c)
        # No logic is permitted to look up a pad by the label.
        self.assertNotIn("strcmp(",c)
        self.assertNotIn("strncmp(",c)
        self.assertNotIn("bbls_write",ui)

if __name__=="__main__":
    unittest.main()
