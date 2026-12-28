#!/usr/bin/env python3
"""Procedural 48kHz stereo soundtrack + frame-synced SFX cues mixed with narration via NumPy."""

from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000
ROOT = Path(__file__).resolve().parent


def read_wav_stereo(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        assert wf.getframerate() == SR, f"Expected {SR}Hz, got {wf.getframerate()}"
        ch = wf.getnchannels()
        n = wf.getnframes()
        raw = wf.readframes(n)
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch == 1:
        data = np.column_stack([data, data])
    else:
        data = data.reshape(-1, ch)[:, :2]
    return data


def write_wav_stereo(path: Path, data: np.ndarray) -> None:
    clipped = np.clip(data, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def add_stereo(mix: np.ndarray, sig: np.ndarray, start_s: float, gain: float = 1.0, pan: float = 0.0) -> None:
    idx = int(round(start_s * SR))
    if idx >= mix.shape[0] or sig.shape[0] == 0:
        return
    end = min(mix.shape[0], idx + sig.shape[0])
    seg = sig[: end - idx]
    if seg.ndim == 1:
        lg = gain * np.cos((pan + 1.0) * np.pi / 4.0)
        rg = gain * np.sin((pan + 1.0) * np.pi / 4.0)
        mix[idx:end, 0] += seg * lg
        mix[idx:end, 1] += seg * rg
    else:
        mix[idx:end] += seg * gain


def synth_whoosh(dur: float = 0.28, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    noise = rng.standard_normal(n).astype(np.float32)
    # Simple moving-average bandpass sweep feel
    win = np.hanning(n).astype(np.float32) ** 1.4
    # Low-pass via cumulative smooth
    k = 18
    smooth = np.convolve(noise, np.ones(k, dtype=np.float32) / k, mode="same")
    body = np.sin(2 * np.pi * (140 + 480 * (t / dur)) * t).astype(np.float32) * 0.22
    return (smooth * 0.65 + body) * win * 0.40


def synth_pop(freq: float = 520.0, dur: float = 0.09) -> np.ndarray:
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    f = freq * (1.0 + 0.55 * np.exp(-t * 48.0))
    phase = 2 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t * 36.0) * np.minimum(1.0, t / 0.004)
    return (np.sin(phase) * env * 0.34).astype(np.float32)


def synth_tick(freq: float = 1150.0, dur: float = 0.045) -> np.ndarray:
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    env = np.exp(-t * 85.0) * np.minimum(1.0, t / 0.002)
    return (np.sin(2 * np.pi * freq * t) * env * 0.16).astype(np.float32)


def synth_impact(dur: float = 0.42) -> np.ndarray:
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    f = 48.0 + 130.0 * np.exp(-t * 22.0)
    phase = 2 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t * 8.5) * np.minimum(1.0, t / 0.005)
    rng = np.random.default_rng(7)
    click = rng.standard_normal(n).astype(np.float32) * np.exp(-t * 60.0) * 0.20
    return ((np.sin(phase) * 0.85 + click) * env * 0.52).astype(np.float32)


def synth_shimmer(dur: float = 0.9) -> np.ndarray:
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.3 * np.exp(-t * 1.4)
    notes = [523.25, 659.25, 783.99, 1046.50]  # C5 major 7 warm resolve
    out = np.zeros(n, dtype=np.float32)
    for i, f in enumerate(notes):
        delay = i * 0.04
        mask = (t >= delay).astype(np.float32)
        out += np.sin(2 * np.pi * f * np.maximum(0.0, t - delay)) * mask * 0.11
    return (out * env).astype(np.float32)


def build_ambient_bed(total_dur: float) -> np.ndarray:
    """Warm, minimal Swiss-editorial electronic bed (108 BPM gentle chords + soft pulse)."""
    n = int(np.ceil(total_dur * SR))
    t = np.arange(n, dtype=np.float32) / SR
    bed = np.zeros((n, 2), dtype=np.float32)

    # Chord progression in A minor / F / C / G (editorial thoughtful tension)
    chords = [
        [220.00, 261.63, 329.63],  # Am
        [174.61, 220.00, 261.63],  # F
        [196.00, 246.94, 293.66],  # G
        [164.81, 246.94, 329.63],  # Em
    ]
    bar_dur = 4.444  # 8 beats at 108 BPM
    n_bars = int(np.ceil(total_dur / bar_dur)) + 1
    for b in range(n_bars):
        chord = chords[b % len(chords)]
        bs = b * bar_dur
        idx0 = int(bs * SR)
        bn = int(bar_dur * SR)
        idx1 = min(n, idx0 + bn)
        if idx0 >= n:
            break
        lt = np.arange(idx1 - idx0, dtype=np.float32) / SR
        env = np.minimum(1.0, lt / 0.55) * np.minimum(1.0, (bar_dur - lt) / 0.65)
        pad_l = np.zeros_like(lt)
        pad_r = np.zeros_like(lt)
        for j, freq in enumerate(chord):
            # Subtle stereo detune for warmth
            pad_l += np.sin(2 * np.pi * (freq * 0.9985) * lt) * (0.042 / (j + 1.0) ** 0.35)
            pad_r += np.sin(2 * np.pi * (freq * 1.0015) * lt) * (0.042 / (j + 1.0) ** 0.35)
            # Soft sub bass root
            if j == 0:
                sub = np.sin(2 * np.pi * (freq * 0.5) * lt) * 0.036
                pad_l += sub
                pad_r += sub
        bed[idx0:idx1, 0] += pad_l * env
        bed[idx0:idx1, 1] += pad_r * env

    # Subtle rhythmic clockwork tick every beat (108 BPM = 0.555s)
    beat = 60.0 / 108.0
    tk_a = synth_tick(880.0, 0.04) * 0.22
    tk_b = synth_tick(660.0, 0.035) * 0.14
    k = 0
    while k * beat < total_dur:
        add_stereo(bed, tk_a if k % 4 == 0 else tk_b, k * beat, gain=1.0, pan=(-0.25 if k % 2 == 0 else 0.25))
        k += 1

    # Fade in & out smoothly
    fi = min(n, int(1.2 * SR))
    fo = min(n, int(2.2 * SR))
    bed[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)[:, None]
    bed[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
    return bed


def main() -> None:
    tl = json.loads((ROOT / "timeline.json").read_text(encoding="utf-8"))
    total_dur = float(tl["total_duration"])
    n = int(np.ceil(total_dur * SR))

    voice_track = np.zeros((n, 2), dtype=np.float32)
    sfx_track = np.zeros((n, 2), dtype=np.float32)

    # 1. Place each scene's narration cleanly
    for sc in tl["scenes"]:
        w = read_wav_stereo(Path(sc["wav"]))
        add_stereo(voice_track, w, sc["start"] + sc["audio_offset"], gain=1.05)

    # 2. Compute smooth voice ducking envelope for background music
    bed = build_ambient_bed(total_dur)
    env_win = int(0.18 * SR)
    voice_energy = np.mean(np.abs(voice_track), axis=1)
    # Fast smooth via downsampled envelope for speed
    hop = 480
    ds = voice_energy[::hop]
    kernel = np.ones(max(3, env_win // hop), dtype=np.float32)
    kernel /= kernel.sum()
    ds_smooth = np.convolve(ds, kernel, mode="same")
    # Duck music to 0.26 during speech, lift to 0.62 during pauses/outro
    duck_ds = np.where(ds_smooth > 0.015, 0.26, 0.62).astype(np.float32)
    duck_ds = np.convolve(duck_ds, np.ones(12, dtype=np.float32) / 12.0, mode="same")
    duck = np.interp(np.arange(n, dtype=np.float32), np.arange(len(duck_ds), dtype=np.float32) * hop, duck_ds)
    bed *= duck[:, None]

    # 3. Place frame-synced SFX cues (never earlier than visual event!)
    for idx, sc in enumerate(tl["scenes"]):
        s0 = sc["start"]
        dur = sc["duration"]
        sid = sc["id"]
        if idx > 0:
            add_stereo(sfx_track, synth_whoosh(0.28, seed=idx + 10), s0 + 0.02, gain=0.45)

        if sid == "s1_hook":
            add_stereo(sfx_track, synth_pop(540, 0.10), s0 + 0.35, gain=0.55, pan=-0.3)
            add_stereo(sfx_track, synth_impact(0.32), s0 + dur * 0.36, gain=0.48, pan=-0.2)
            add_stereo(sfx_track, synth_impact(0.32), s0 + dur * 0.68, gain=0.48, pan=0.25)
        elif sid == "s2_title":
            add_stereo(sfx_track, synth_pop(440, 0.12), s0 + 0.28, gain=0.45)
            add_stereo(sfx_track, synth_tick(980, 0.06), s0 + 0.72, gain=0.45)
            add_stereo(sfx_track, synth_tick(1120, 0.06), s0 + 0.88, gain=0.45)
            add_stereo(sfx_track, synth_tick(1280, 0.06), s0 + 1.04, gain=0.45)
        elif sid == "s3_accel":
            add_stereo(sfx_track, synth_pop(580, 0.09), s0 + 0.35, gain=0.48, pan=-0.4)
            add_stereo(sfx_track, synth_pop(660, 0.09), s0 + dur * 0.36, gain=0.48, pan=0.0)
            add_stereo(sfx_track, synth_pop(740, 0.09), s0 + dur * 0.64, gain=0.48, pan=0.4)
        elif sid == "s4_jagged":
            for j in range(6):
                freq = 780 - j * 65
                add_stereo(sfx_track, synth_tick(freq, 0.055), s0 + 0.45 + j * 0.18, gain=0.45, pan=-0.45 + j * 0.18)
        elif sid == "s5_oversight":
            add_stereo(sfx_track, synth_pop(490, 0.10), s0 + 0.30, gain=0.48, pan=-0.2)
            add_stereo(sfx_track, synth_impact(0.35), s0 + dur * 0.35, gain=0.42, pan=-0.2)
            add_stereo(sfx_track, synth_pop(420, 0.11), s0 + dur * 0.63, gain=0.48, pan=0.3)
        elif sid == "s6_brakes":
            add_stereo(sfx_track, synth_impact(0.45), s0 + 0.45, gain=0.62, pan=-0.3)
            for j in range(4):
                add_stereo(sfx_track, synth_tick(900 + j * 90, 0.05), s0 + dur * 0.44 + j * 0.55, gain=0.45, pan=0.25)
        elif sid == "s7_takeaways":
            add_stereo(sfx_track, synth_pop(520, 0.09), s0 + 0.35, gain=0.42, pan=-0.35)
            add_stereo(sfx_track, synth_pop(620, 0.09), s0 + dur * 0.33, gain=0.42, pan=0.0)
            add_stereo(sfx_track, synth_pop(720, 0.09), s0 + dur * 0.63, gain=0.42, pan=0.35)
            add_stereo(sfx_track, synth_shimmer(1.1), s0 + dur * 0.84, gain=0.58)

    mix = voice_track + bed + sfx_track

    # Gentle RMS normalize toward -15 dBFS with true-peak ceiling < -0.7 dBFS
    rms = float(np.sqrt(np.mean(mix ** 2)) + 1e-9)
    target_rms = 10 ** (-15.0 / 20.0)
    gain = min(target_rms / rms, 2.2)
    mix *= gain
    peak = float(np.max(np.abs(mix)))
    if peak > 0.91:
        mix *= 0.91 / peak

    out_wav = ROOT / "audio" / "master_mix.wav"
    write_wav_stereo(out_wav, mix)
    final_rms_db = 20 * np.log10(float(np.sqrt(np.mean(mix ** 2)) + 1e-9))
    final_peak_db = 20 * np.log10(float(np.max(np.abs(mix)) + 1e-9))
    print(f"Master audio saved: {out_wav} | dur={n/SR:.2f}s | RMS={final_rms_db:.1f} dBFS | peak={final_peak_db:.1f} dBFS")


if __name__ == "__main__":
    main()
