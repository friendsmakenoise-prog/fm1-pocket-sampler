# v0.7.1 — Mixer Performance Mutes + Input Safety

- First five white keys on every MIXER layer now toggle A / B / C / FM / DR mute.
- Muted sources use a tiny de-click ramp before the dry/send split; new delay/lo-fi feed stops while existing delay tails are preserved.
- Mixer screen/keybed now shows mute state clearly.
- `ChannelFxSettings` carries portable mute state and MixerFx tests cover dry mute plus preserved delay tails.
- Sampler utility/placeholder pages no longer edit trim/chops, arm MAN capture or respond to hidden sampler edit controls.
- Synth pages only accept K/SELECT/PRESETS/ALGORITHM edits when the current page visibly owns those controls; GLOBAL/FX no longer fall through to main operator editing.
- Removed two undocumented duplicate SEL actions: SEL no longer toggles sampler LINK CHOPS outside MAN+REC, and no longer triggers the selected drum pad. OCT- and the drum keybed remain the dedicated controls.
- HOME safe-navigation, global MASTER, global PLAY/STOP and explicit page-navigation buttons remain unchanged.
- v0.7.0 Undo and HALF/DOUBLE SEQ TOOLS remain unchanged.

Hardware cost is negligible: five mute flags, five tiny de-click gain states and control-routing checks; no new audio buffer or DSP engine.
