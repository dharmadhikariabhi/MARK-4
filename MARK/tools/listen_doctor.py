"""listen_doctor.py — measure the microphone path instead of guessing about it.

Run this on the machine where the assistant cannot hear you:

    python tools/listen_doctor.py               # 6 s recording
    python tools/listen_doctor.py --seconds 10
    python tools/listen_doctor.py --tone        # also play a test tone and
                                                # measure what the mic hears back
    python tools/listen_doctor.py --list        # only list devices, no opening

It reproduces the app's own choices rather than describing them: the device list
comes from core/audio_devices (the picker the settings drawer shows), the
microphone is opened exactly the way main.py opens it — 16 kHz, mono, int16, 1024
frame blocks, through a callback — and every level is reported both raw (dBFS)
and through main.py's own 0..1 mapping, because "the mic works" and "the mic
works *for this app*" are different questions.

The last section optionally plays a tone through the chosen speakers while
recording, which is the only way to measure the one number the echo guard needs
from your room: how much of the speaker's sound comes back through the
microphone. It prints the verdict, writes a WAV you can listen to, and states the
next action for each failure.

Nothing is uploaded, nothing is stored, and the app does not need to be running.
"""
from __future__ import annotations

import argparse
import json
import math
import platform
import sys
import time
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

# ── The app's constants, mirrored ─────────────────────────────────────────────
# Kept in step with main.py by hand: if these ever drift, the doctor measures
# something the app does not do, which is worse than not measuring at all.
SEND_RATE = 16000     # main.py SEND_SAMPLE_RATE
RECV_RATE = 24000     # main.py RECEIVE_SAMPLE_RATE
BLOCK     = 1024      # main.py CHUNK_SIZE
LEVEL_FLOOR = 60.0    # main.py _LEVEL_FLOOR
LEVEL_FULL  = 2600.0  # main.py _LEVEL_FULL

MIN_LEVEL = 0.06      # core/echo.py _MIN_LEVEL   — below this: room noise
WARMUP_BAR = 0.23     # core/echo.py _WARMUP_MIN_USER — voice bar while warming
TAIL_MARGIN = 0.25    # main.py _TAIL_MARGIN

_ok   = lambda s: print(f"  [ok]   {s}")
_warn = lambda s: print(f"  [WARN] {s}")
_bad  = lambda s: print(f"  [FAIL] {s}")
_info = lambda s: print(f"         {s}")


def _pcm_level(samples) -> float:
    """main.py's level mapping, verbatim — the number the HUD and the guard see."""
    try:
        x = np.asarray(samples, dtype=np.float32)
        if x.size == 0:
            return 0.0
        rms = float(np.sqrt(np.mean(x * x)))
    except Exception:
        return 0.0
    if rms <= LEVEL_FLOOR:
        return 0.0
    return min(1.0, (rms - LEVEL_FLOOR) / (LEVEL_FULL - LEVEL_FLOOR))


def _dbfs(samples) -> float:
    x = np.asarray(samples, dtype=np.float32)
    if x.size == 0:
        return -120.0
    rms = float(np.sqrt(np.mean(x * x)))
    return 20.0 * math.log10(max(rms, 1e-6) / 32768.0)


def _cfg() -> dict:
    try:
        return json.loads((ROOT / "config" / "api_keys.json").read_text(encoding="utf-8"))
    except Exception as e:
        _warn(f"could not read config/api_keys.json ({e}) — using defaults")
        return {}


# ── Sections ──────────────────────────────────────────────────────────────────

def section_config(cfg: dict) -> list[str]:
    """The gates that decide whether the microphone is streamed at all."""
    print("\n[1] Settings that gate the microphone")
    notes = []
    wake = bool(cfg.get("wake_word_enabled", False))
    ptt  = bool(cfg.get("push_to_talk_enabled", False))
    pro  = bool(cfg.get("proactive_audio", True))
    turn = cfg.get("turn_tuning") or {}
    _info(f"wake_word_enabled   : {wake}")
    _info(f"push_to_talk_enabled: {ptt}")
    _info(f"proactive_audio     : {pro}   (turn_tuning enabled: {bool(turn.get('enabled', False))})")
    _info(f"saved input device  : {cfg.get('input_device') or '(system default)'}")
    _info(f"saved output device : {cfg.get('output_device') or '(system default)'}")

    if wake:
        _warn("Wake word is ON: the mic is streamed only AFTER 'Hey Jarvis'. If it "
              "never wakes, the microphone says nothing to the model at all.")
        notes.append("wake word on — test 'Hey Jarvis' (and ⚙ → WAKE WORD → WAKE NOW)")
    if ptt:
        _bad("Push-to-talk is ON: the microphone is CLOSED unless Ctrl+Space is held. "
             "This is the single most common cause of 'it cannot hear me'.")
        notes.append("push-to-talk on — hold Ctrl+Space while speaking")
    if pro:
        _warn("Proactive audio is ON: the model may decide an utterance was not "
              "addressed to it and stay silent. If replies feel a turn late, turn "
              "this off in config/api_keys.json (proactive_audio: false).")
    return notes


def section_devices(cfg: dict) -> tuple[int | None, str]:
    """What the app's own picker lists, and what it would open."""
    print("\n[2] What the app would open")
    try:
        import sounddevice as sd
    except Exception as e:
        _bad(f"sounddevice is not importable ({e}) — run from the app's folder with its venv")
        return None, ""

    try:
        for i, api in enumerate(sd.query_hostapis()):
            _info(f"host API {i}: {api.get('name')}  "
                  f"({len(api.get('devices', []))} devices)")
    except Exception as e:
        _warn(f"query_hostapis failed: {e}")

    try:
        from core import audio_devices
        audio_devices.configure(SEND_RATE, RECV_RATE)
        ins = audio_devices.list_devices("input")
        outs = audio_devices.list_devices("output")
        _ok(f"picker lists {len(ins)} input / {len(outs)} output devices "
            f"(after filtering + opening each one)")
        for n in ins:
            _info(f"  in : {n}")
        name = cfg.get("input_device") or ""
        idx = audio_devices.resolve(name, "input")
        if idx is None and name:
            _bad(f"saved microphone '{name}' could NOT be opened at {SEND_RATE} Hz "
                 f"on any host API — the app will fall back to the system default.")
            _info("This alone explains a wrong or silent microphone.")
        elif idx is not None:
            dev = sd.query_devices(idx)
            _ok(f"saved microphone resolves to index {idx}: {dev.get('name')}")
        else:
            _ok("no saved microphone — the app uses the system default")
        return idx, name
    except Exception as e:
        _warn(f"could not use core/audio_devices ({e}) — falling back to raw sounddevice")
        try:
            default_in = sd.default.device[0]
            _info(f"system default input index: {default_in}")
            return (default_in if default_in is not None and default_in >= 0 else None), ""
        except Exception:
            return None, ""


def section_recording(idx: int | None, seconds: float, tone: bool) -> float:
    """Open the mic the way main.py does and report what actually arrives."""
    print(f"\n[3] Recording {seconds:.0f} s from the microphone the app would use")
    _info("Speak normally, the way you would to the assistant. Silence is fine too.")
    try:
        import sounddevice as sd
    except Exception as e:
        _bad(f"sounddevice missing: {e}")
        return -1.0

    frames: list[np.ndarray] = []
    peaks: list[float] = []

    def cb(indata, n, _t, status):
        if status:
            print(f"         stream status: {status}")
        frames.append(indata.copy())
        peaks.append(_pcm_level(indata))

    out_stream = None
    out_latency = None
    try:
        # Simultaneously open the speakers at 24 kHz, exactly as the app does.
        # On a Bluetooth headset this is the risky combination: many of them
        # cannot run a 16 kHz capture and a 24 kHz playback at the same time,
        # and whichever side opens second fails.
        try:
            out_stream = sd.RawOutputStream(samplerate=RECV_RATE, channels=1,
                                            dtype="int16", blocksize=BLOCK,
                                            device=None)
            out_stream.start()
            out_latency = getattr(out_stream, "latency", None)
            _ok(f"speaker stream ALSO open at {RECV_RATE} Hz "
                f"(reported latency {out_latency if out_latency is not None else '?'} s)")
        except Exception as e:
            _bad(f"speaker stream could NOT be opened at {RECV_RATE} Hz: {e}")
            _info("The app needs the speaker and the microphone open at the same time.")
            _info("On Windows, a Bluetooth headset often cannot do both — try the "
                  "headset for one and the built-in devices for the other.")

        st = sd.InputStream(samplerate=SEND_RATE, channels=1, dtype="int16",
                            blocksize=BLOCK, device=idx, callback=cb)
        with st:
            t_start = time.time()
            reported = 0
            while time.time() - t_start < seconds:
                time.sleep(0.5)
                done = time.time() - t_start
                if done >= reported + 1.0 and peaks:
                    reported = int(done)
                    window = frames[-int(SEND_RATE / BLOCK):]      # last second
                    pk = max(peaks[-int(SEND_RATE / BLOCK):]) if peaks else 0.0
                    db = _dbfs(np.concatenate(window)) if window else -120.0
                    _info(f"  t={reported:>2}s  level {pk:.3f}   ({db:.0f} dBFS)")
    except Exception as e:
        _bad(f"microphone could not be opened exactly as the app opens it: {e}")
        _info("If this is Windows error 32 / 'not supported', the endpoint does not "
              "accept 16 kHz — pick another device in ⚙ → AUDIO DEVICES.")
        return -1.0
    finally:
        if out_stream is not None:
            try:
                out_stream.stop(); out_stream.close()
            except Exception:
                pass

    if not frames:
        _bad("the stream opened but delivered no blocks at all")
        return -1.0

    audio = np.concatenate(frames)
    peak_level = max(peaks) if peaks else 0.0
    peak_db = _dbfs(audio)
    print()
    _info(f"blocks received : {len(frames)}  (~{len(frames) * BLOCK / SEND_RATE:.1f} s)")
    _info(f"loudest level   : {peak_level:.3f}  ({peak_db:.1f} dBFS)")
    _info(f"audio sent to the model would have been: "
          f"{'streamed' if peak_level > MIN_LEVEL else 'mostly dropped'}")

    if peak_level <= 0.001:
        _bad("DIGITAL SILENCE — the device delivered nothing above the noise floor.")
        _info("Check, in this order: the headset's own mute switch; Windows Sound "
              "settings → Input (is it this device, and is its level up?); Windows "
              "Privacy → Microphone (allow desktop apps); then pick another "
              "microphone in ⚙ → AUDIO DEVICES.")
    elif peak_level < 0.05:
        _warn(f"Very quiet ({peak_db:.0f} dBFS). The app streams it, but speech this "
              f"low sits near the point where the echo guard stops trusting speech "
              f"(level {MIN_LEVEL}). Raise the input level in Windows sound settings "
              f"or move the mic closer.")
    else:
        _ok("Speech-level signal present — the microphone itself is working.")

    wav = HERE / "listen_doctor_capture.wav"
    try:
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SEND_RATE)
            w.writeframes(audio.tobytes())
        _info(f"recording written to {wav} — play it back to hear what the app heard")
    except Exception as e:
        _warn(f"could not write the WAV: {e}")
    return peak_level


def section_echo(idx: int | None, seconds: float) -> None:
    """Measure what the speakers put back into the microphone."""
    print(f"\n[4] Echo measurement (playing {seconds:.0f} s of tone through the speakers)")
    try:
        import sounddevice as sd
    except Exception as e:
        _bad(f"sounddevice missing: {e}")
        return

    sr_out = RECV_RATE
    t = np.arange(int(sr_out * seconds)) / sr_out
    # A warble rather than a steady tone: a steady sine can cancel against itself
    # off a wall, and would under-report the echo a voice actually produces.
    wav = (0.25 * np.sin(2 * np.pi * (440 + 60 * np.sin(2 * np.pi * 3 * t)) * t))
    pcm = (wav * 32767).astype(np.int16)

    captured: list[np.ndarray] = []
    levels: list[float] = []

    def cb(indata, n, _t, status):
        captured.append(indata.copy())
        levels.append(_pcm_level(indata))

    try:
        st = sd.InputStream(samplerate=SEND_RATE, channels=1, dtype="int16",
                            blocksize=BLOCK, device=idx, callback=cb)
        with st:
            out = sd.RawOutputStream(samplerate=sr_out, channels=1, dtype="int16",
                                     blocksize=BLOCK)
            out.start()
            out.write(pcm.tobytes())
            time.sleep(0.4)          # let the tail clear
            out.stop(); out.close()
    except Exception as e:
        _bad(f"could not measure echo: {e}")
        return

    if not captured:
        _bad("no microphone blocks during playback")
        return

    mic = np.concatenate(captured)
    played_level = _pcm_level(pcm)
    heard_level = max(levels) if levels else 0.0
    gain = (heard_level / played_level) if played_level > 0 else 0.0
    print()
    _info(f"level we played          : {played_level:.3f}")
    _info(f"loudest level at the mic : {heard_level:.3f}")
    _info(f"echo gain (mic / played) : {gain:.2f}")
    _info(f"echo tail the app would use: "
          f"~{(0.2 + TAIL_MARGIN):.2f} s  (device latency + {TAIL_MARGIN} s margin)")
    if heard_level <= MIN_LEVEL:
        _ok("Almost no echo — headphones, or a microphone well away from the "
            "speaker. The assistant will hear you immediately after it stops talking.")
    else:
        _warn(f"The room returns the assistant's own voice at level {heard_level:.3f}. "
              f"The echo guard subtracts it; a voice has to stand above {WARMUP_BAR} "
              f"on the guard's spectral test to be recognised during the first "
              f"exchange of a session.")
        _info("Headphones, or turning the speakers down, is the reliable fix. It is "
              "not a microphone problem — it is the signal the microphone has to "
              "find you inside.")


def main() -> int:
    ap = argparse.ArgumentParser(description="Measure the assistant's listening path.")
    ap.add_argument("--seconds", type=float, default=6.0,
                    help="recording length (default 6)")
    ap.add_argument("--tone", action="store_true",
                    help="also play a tone and measure the echo it produces")
    ap.add_argument("--list", action="store_true",
                    help="list devices and settings only; open nothing")
    args = ap.parse_args()

    # Same reason main.py does it: a device name or a status line can carry a
    # character the console's code page has no room for, and a diagnostic that
    # dies on its own output is no diagnostic.
    for stream in ("stdout", "stderr"):
        try:
            s = getattr(sys, stream, None)
            if s is not None and hasattr(s, "reconfigure"):
                s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    print("=" * 72)
    print("MARK listening doctor")
    print(f"  python {platform.python_version()} on {platform.system()} "
          f"{platform.release()}")
    print(f"  app folder: {ROOT}")
    print("=" * 72)

    cfg = _cfg()
    notes = section_config(cfg)
    idx, name = section_devices(cfg)
    if args.list:
        print("\n(list only — nothing was opened)")
        return 0

    if idx is not None:
        peak = section_recording(idx, args.seconds, args.tone)
        if peak > 0 and args.tone:
            section_echo(idx, 2.0)

    print("\n" + "=" * 72)
    print("What to do with this")
    print("=" * 72)
    if notes:
        for n in notes:
            print(f"  · {n}")
    print("  · If the recording is silent, it is a device/mute problem, not a "
          "software one.")
    print("  · If the recording is loud and clear but the assistant still misses "
          "your first words, send the log lines starting with '[JARVIS] 🎤' and "
          "'[Audio]' — they name the exact device and host API in use.")
    print("  · ⚙ → AUDIO DEVICES in the app shows the same list this tool does; "
          "picking a different microphone there is the fastest test.")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
