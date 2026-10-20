# Beta 8.7.2: JieLi forward-declaration build correction

The original Beta872 source patch compiled to an early live chop trigger containing
`bb40_active_slices` at approximately generated line 13979, but its only declaration
was later at approximately generated line 15890. The JieLi/clang compiler correctly
refused the undeclared identifier.

The corrected source patch MOVES the original `static volatile uint8_t
bb40_active_slices;` declaration earlier, immediately after `bb410_active_track`.
It removes the old late declaration. There is still exactly ONE variable;
static RAM, chop decisions, LED duty, compressor DSP, and custom ROM banks
are not changed by this fix.

Two new offline regressions check declaration order and compile+execute the
actual early `bb_chop_trigger` routine as native C, including rejection of an
out-of-range chop. Exact FM-1_775 source reversal and strict SHA-256 pins remain.

The generated FM-1_776 source SHA-256 is:
37ce6ba09913cbe50588b0a85b88a436fc6af0d4533318a3c155479206bae9a5

Review-only, NOT hardware approved until a full JieLi build and independent audit.
