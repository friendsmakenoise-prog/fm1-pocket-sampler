#!/usr/bin/env python3
"""Companion native launcher MIDI probe. No messages sent and no device writes.

Exit 0: identifiable FM-1 input and output; 5: other MIDI in/out; 10: usable
backend without connected pair; 20: missing/nonfunctional MIDI backend.
"""
from __future__ import annotations
import sys


def assess(inputs, outputs):
    terms = ('felucca', 'fm-1', 'fm1', 'b-boy', 'b_boy')
    mi = [x for x in inputs if any(k in x.lower() for k in terms)]
    mo = [x for x in outputs if any(k in x.lower() for k in terms)]
    if mi and mo:
        return 0
    if inputs and outputs:
        return 5
    return 10


def main():
    try:
        import mido
        import rtmidi  # fail early if RtMidi cannot be imported
        mido.set_backend('mido.backends.rtmidi')
        inputs = mido.get_input_names()
        outputs = mido.get_output_names()
    except Exception as error:
        print('MIDI ERROR: ' + type(error).__name__ + ': ' + str(error), flush=True)
        return 20
    print('MIDI inputs: '+repr(inputs)+'; outputs: '+repr(outputs), flush=True)
    return assess(inputs, outputs)


if __name__ == '__main__':
    sys.exit(main())
