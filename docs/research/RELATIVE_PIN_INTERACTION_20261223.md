# Relative pin: four-world interaction and concentrated but unproven structure

GPT, base d2febf5. [Runner](../../research/active/inspector/relative_pin_interaction.py).
Same SF16 network and exposed B/C roots as [absolute screen](PIN_MICROSTRUCTURE_20261223.md).
Equal-distance slider attacks a front pawn/minor/rook with queen behind it,
versus a different ray. Remove the rear queen in both worlds, fixed full-board
stack, recompute. The interaction I is the value of the queen in free geometry
minus the value of the queen in aligned geometry. It is not the cost of
moving the front piece, or an absolute pin; legal mobility is unconstrained.
All input worlds valid, no check, same kings. The transformer accumulator
interaction exactly zero, PSQT at most 2 raw units. Exact dense-tail
parity with the existing audited routine on full boards.

Preregistration 2b797cb. During execution a source inspection identified
a second blocker between front piece and queen that invalidated the intended
ray. Corrected independently of the estimates in 2f54773, retained original.
Original 185/107 cases: mean +7.00/+5.01 cp; corrected 179/103:
mean +2.55/-3.05, median -3.88/-3.35, absolute mean 100.4/108.0 cp.
**No replicated signed mean.** The first run is invalid for the relative-pin
interpretation, not silently discarded. Three targeted regressions pass
(including intervening blocker).

B top32 chosen by signed reduction of I, on corrected C remove +11.19 cp,
vs dose-matched 95th percentile +2.06 cp (200 sets). This is a systematic
signed component with opposing components; the aggregate sign changes and
cannot justify a fraction of an established price or pin-specific semantics.
Follow-up hypothesis: compare aligned and not-aligned interventions that
keep queen-threat/escape/legal capture affordances fixed, independently of
pin labels. Reuse candidate families rather than rerun speculative top32.

Raw results SHA-256: original
df3e25ec485f2f277c63ecb2603ad93a583adc457c678b64a3bbc71166dbf7f0,
corrected 2daa28c0dded8ce3d6dfff3aac0af3814daa98170ed1dceac9fb6a8ca917d393.
