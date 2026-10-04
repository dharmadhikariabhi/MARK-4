"""Regression test for the echo tail — the part of listening that can lose words.

Why this exists
---------------
`EchoGuard.is_user_speech()` is consulted from the microphone callback only
while the speakers may still be finishing the assistant's last sentence (the
"echo tail"). Whatever it returns there decides whether the user's opening words
are streamed to the model or dropped, and until recently it returned "drop"
unconditionally until it had seen 16 blocks of this room — a state a fresh
session reaches only after a couple of replies, because the guard is never
consulted outside a tail. Replying the instant JARVIS stopped talking lost the
start of the sentence, silently, with nothing in the log.

These cases are synthetic on purpose: a room cannot be put in CI, but the
decision boundary can. Every case is expressed in the units the module measures
in — a spectral residual, from 0.0 (exactly what we played) to 1.0 (nothing we
played explains it) — using the numbers from the table in core/echo.py.

Run:  python tools/test_echo_guard.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.echo import EchoGuard, band_energies, _WARMUP  # noqa: E402

SR_OUT = 24000
BLOCK = int(SR_OUT * 0.064)     # 1536 samples ≈ the 64 ms the mic blocks run at


def _voice(f1: float, f2: float, f3: float, f0: float = 120.0,
           dur: float = BLOCK / SR_OUT) -> np.ndarray:
    """A crude vowel: a harmonic stack shaped by three formants.

    Two of these with different formants stand in for two different voices — the
    property the guard actually relies on, because an echo is a *copy* of what we
    played and a person is not.
    """
    t = np.arange(int(SR_OUT * dur)) / SR_OUT
    x = np.zeros_like(t)
    for k in range(1, 60):
        f = f0 * k
        a = (np.exp(-((f - f1) / 220.0) ** 2)
             + 0.8 * np.exp(-((f - f2) / 320.0) ** 2)
             + 0.5 * np.exp(-((f - f3) / 420.0) ** 2))
        if a > 1e-3:
            x += a * np.sin(2 * np.pi * f * t + k)
    x /= (np.abs(x).max() + 1e-9)
    return (x * 32767 * 0.8).astype(np.int16)


OURS = _voice(700, 1200, 2600)      # the assistant's own timbre
THEIRS = _voice(320, 2350, 3400)    # a different one


def _fresh(played: int, played_level: float = 0.7) -> tuple[EchoGuard, float]:
    """A guard with `played` blocks of our own voice in its recent history."""
    g = EchoGuard()
    t0 = time.monotonic()
    for i in range(played):
        g.note_output(OURS, SR_OUT, played_level, when=t0 + i * 0.064)
    return g, t0 + played * 0.064


def _check(name: str, got: bool, want: bool) -> bool:
    ok = got == want
    print(f"  {'PASS' if ok else 'FAIL'}  {name}   (got {got}, want {want})")
    return ok


def main() -> int:
    passed = 0
    total = 0
    print("Echo tail — is this block the user, or our own voice coming back?")

    # ── 1. A user answering immediately, before the room has been measured ──
    # This is the case that was broken. The guard has almost nothing learned
    # (`_residuals` short ⇒ warming), which is exactly the state it is in for the
    # first reply or two of every session.
    g, now = _fresh(4)
    assert g.warming, "expected a warming guard for this case"
    total += 1
    passed += _check("immediate reply, room not yet measured",
                     g.is_user_speech(THEIRS, SR_OUT, 0.35, when=now + 0.03), True)

    # ── 2. The same instant, but what the microphone hears is our own echo ──
    # Must still be dropped: this is the fault the guard exists for, and the
    # fix above must not have opened a door for it.
    g, now = _fresh(4)
    total += 1
    passed += _check("our own echo, room not yet measured",
                     g.is_user_speech(OURS, SR_OUT, 0.30, when=now + 0.03), False)

    # ── 3. Silence in the tail is never speech ──────────────────────────────
    g, now = _fresh(4)
    total += 1
    passed += _check("silence",
                     g.is_user_speech(np.zeros(BLOCK, dtype=np.int16), SR_OUT, 0.0,
                                      when=now + 0.03), False)

    # ── 4. Once the room IS measured, a quieter user still gets through ─────
    # 16+ blocks of our own echo: the guard is warm and judging on the learned
    # bar rather than the conservative warm-up one.
    g, now = _fresh(4)
    for i in range(_WARMUP + 4):        # feed it echo-only tails
        g.is_user_speech(OURS, SR_OUT, 0.30, when=now + 0.03 + i * 0.064)
    total += 1
    passed += _check("warm: user answers (softer than the echo)",
                     g.is_user_speech(THEIRS, SR_OUT, 0.22,
                                      when=time.monotonic() + 0.001), True)

    # ── 5. ...and echo is still echo when warm ──────────────────────────────
    g, now = _fresh(4)
    for i in range(_WARMUP + 4):
        g.is_user_speech(OURS, SR_OUT, 0.30, when=now + 0.03 + i * 0.064)
    total += 1
    passed += _check("warm: our own echo",
                     g.is_user_speech(OURS, SR_OUT, 0.30,
                                      when=time.monotonic() + 0.001), False)

    # ── 6. A block with nothing playing behind it is theirs, always ─────────
    total += 1
    passed += _check("nothing playing at all",
                     EchoGuard().is_user_speech(THEIRS, SR_OUT, 0.35), True)

    print(f"\n{passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
