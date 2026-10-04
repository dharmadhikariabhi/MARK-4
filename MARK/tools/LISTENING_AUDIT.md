# Listening audit — microphone → model

Scope: every gate between `sd.InputStream` and `session.send_realtime_input` in
`main.py`, plus the pieces that decide what reaches it (`core/echo.py`,
`core/audio_devices.py`). Verified by reading the path end to end, by a synthetic
regression test of the echo guard (`tools/test_echo_guard.py`) and by running
`tools/listen_doctor.py` against a stubbed audio backend.

## What was actually wrong

### 1. The echo tail dropped the opening words of a reply — fixed

`_listen_audio` calls `EchoGuard.is_user_speech()` only inside the echo tail, and
the guard refused to judge anything until it had measured 16 blocks of the room.
A tail lasts a fraction of a second, so a fresh session reached that state only
after two or three replies — and until then **every** block in the tail was
dropped, including a person answering immediately. Nothing was logged; the words
simply were not there.

Warm-up now judges against a bar taken from the module's own measurements
(`_WARMUP_MIN_USER = 0.23`: above every echo this module has recorded, below a
distinct voice) instead of refusing to judge. Ambiguity still resolves to "our
echo".

Measured with the same synthetic room, residual where 0.0 = exactly what we
played and 1.0 = nothing we played explains it:

| block | residual | warm-up bar 0.23 | warm bar ≈0.15 |
|---|---|---|---|
| our own echo | 0.000 | dropped | dropped |
| a distinct voice | 0.757 | **passed** | passed |
| a similar voice (close F1) | 0.173 | dropped | **passed** |
| a similar voice (same F2) | 0.052 | dropped | dropped |

So: the first reply of a session now survives when the speaker's timbre differs
from the assistant's — and a voice that close to it still waits the second or
two the room takes to measure. That limit is real and stated rather than tuned
away; `_BLOCKS_NOISY` exists for the same reason.

Evidence: `tools/test_echo_guard.py` is 6/6 on the new code and 5/6 on the code
at `HEAD` — the failing case is exactly "immediate reply, room not yet measured".

### 2. INTERRUPT between replies silenced the next answer — fixed

`interrupt()` armed `_interrupted`, the flag that makes the receive loop discard
a turn's audio. Pressing INTERRUPT (or ESC) while nothing was playing therefore
threw away the *next* reply — the assistant appeared not to have heard the
question. The flag is now set only when audio is genuinely in flight; otherwise
the press is a no-op that tidies the mouth up.

### 3. Microphone blocks the queue refused vanished without a word — fixed

`self.out_queue.put_nowait` ran inside a `call_soon_threadsafe` callback, which
has nowhere to raise to: a full queue (a send stalled behind a reconnect) meant
120 blocks a second disappearing silently. Posting now goes through `_post_mic`,
which counts refusals and reports them at 1, 50 and every 500, with one line in
the activity log.

### 4. Choosing the microphone blocked the event loop — fixed

`audio_devices.resolve()` enumerates host APIs and *opens* every candidate to
prove it runs at 16 kHz. It was called directly from `_listen_audio` and
`_play_audio` — asyncio tasks sharing the loop with playback and with the socket
the microphone feeds — so the first thing said after connecting went nowhere
while the loop was busy. Both lookups now run off the loop.

### 5. Two device enumerations could run at once — fixed

The startup prefetch thread and a `resolve()` that lost the race with it could
enumerate in parallel. Since each candidate is verified by opening it, the two
took the same endpoints from each other and the loser reported a working device
as unusable — the "it picked the wrong microphone today" class of bug. One
lock now; the second caller gets the first caller's answer.

### 6. A dead input was indistinguishable from a quiet user — fixed

Five seconds of a completely dead input (mute switch, an endpoint the OS has
re-routed, Windows Privacy settings) now says so in the log and names the device.
The test reads the **raw** level, not the HUD's 0..1 scale — that scale bottoms
out at the noise floor, so both cases read 0.0 through it and only the raw figure
can tell them apart. A quiet room is never reported.

### 7. The server's own `interrupted` was ignored — fixed

When the model abandoned a turn, playback kept going and the speaking flag kept
gating the microphone. `LiveServerContent.interrupted` now stops the turn
through the same path the button uses, without the log line.

## What is not a bug, but is worth checking on the machine

* **Proactive audio is on.** The model may judge an utterance not addressed to it
  and stay quiet; if replies feel a turn late, set `"proactive_audio": false`.
* **A Bluetooth headset on Windows often cannot do 16 kHz capture and 24 kHz
  playback at the same time.** Whichever side opens second fails, and the app
  falls back to the system default and logs it. `listen_doctor.py` opens both at
  once specifically to catch this.
* **Push-to-talk and wake word** both close the microphone by design.
* **The room.** On speakers, the echo guard has to find a voice inside the
  assistant's own returning sound. Headphones remove the problem entirely.

## Reproducing

```bash
python tools/test_echo_guard.py    # the echo-tail decisions, no audio hardware
python tools/listen_doctor.py      # this machine: devices, levels, echo, WAV
python tools/listen_doctor.py --tone
```
