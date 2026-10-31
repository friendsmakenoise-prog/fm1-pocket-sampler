"""Companion-side intent and safety policy for future FM-1 sound swapping.

Pure state planning; NO MIDI send, NOR writes or backup authority. The actual
FM-1_803 only implements CRC receipt rehearsal, NOT persistent replacement.
"""
from __future__ import annotations
from dataclasses import dataclass

PHRASE_CHOICES = ('Back Up & Replace', 'Replace Anyway', 'Cancel')
ASSET_KINDS = ('phrase', 'drum', 'dx7_50', 'bass_bank')

@dataclass(frozen=True)
class SwapIntent:
    kind: str
    target: str
    choice: str
    stage_only: bool
    may_send_destructive_command: bool
    preserve_sequences: bool
    preserve_pad_note: bool
    explanation: str


def plan(kind: str, target: str, *, blank_project: bool = False,
         choice: str = 'Cancel', complete_companion_backup: bool = False,
         firmware_identity: str = 'FM-1_803') -> SwapIntent:
    if kind not in ASSET_KINDS:
        raise ValueError('Unknown sound category')
    if kind == 'phrase':
        if target not in 'ABC' or len(target) != 1:
            raise ValueError('Phrase target must be A, B or C')
        if choice not in PHRASE_CHOICES:
            raise ValueError('Explicit phrase decision required')
        if choice == 'Cancel':
            return SwapIntent(kind,target,choice,True,False,True,False,'Cancelled; existing sound preserved')
        if not blank_project:
            raise ValueError('Phrase swapping is initially allowed only on a blank/new project')
        if choice == 'Back Up & Replace' and not complete_companion_backup:
            raise ValueError('Back Up & Replace needs a VERIFIED complete Companion backup of audio and project state')
        note = ('Backup verified' if choice == 'Back Up & Replace' else
                'Owner explicitly chose Replace Anyway without making a backup')
        return SwapIntent(kind,target,choice,True,False,True,False,
             f'{note}; {firmware_identity} can stage/rehearse but cannot replace audio')
    if kind == 'drum':
        if not target.isdigit() or not 1 <= int(target) <= 16:
            raise ValueError('Drum pad 1–16 required')
        return SwapIntent(kind,target,'No backup prompt',True,False,True,True,
             'Staged one-shot would replace pad audio in place; MIDI note, pad mapping and steps preserved')
    if kind == 'dx7_50':
        if target != 'bank50': raise ValueError('Choose exact 50-voice DX7 bank')
    else:
        if target != 'bank':raise ValueError('Choose validated bass preset bank')
    return SwapIntent(kind,target,'Stage only',True,False,True,False,
         'Sound bank may be prepared in Companion; on-device installation not implemented')
