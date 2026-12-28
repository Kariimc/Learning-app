#!/usr/bin/env python3
"""Audio pass: extra voice clips cut from the Mabel recordings, plus sound
effects and a gentle theme tune.

The extra voice clips are slices of the existing letter recordings
("H. Huh. Hat."), so they keep the same recorded voice. Sound effects and music
are synthesised here as soft marimba-like tones. Needs numpy and ffmpeg.
"""
import os
import subprocess
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO = os.path.join(ROOT, "assets", "audio")
VOICE = os.path.join(AUDIO, "voice", "mabel")
SR = 22050

# key -> (source letter clip, start s, end s)
CLIPS = {
    "apple": ("letter_a", 2.02, 2.56),
    "egg": ("letter_e", 2.50, 3.04),
    "goat": ("letter_g", 1.98, 2.66),
    "hat": ("letter_h", 1.88, 2.32),
    "word_i": ("letter_i", 0.0, 0.56),
    "rabbit": ("letter_r", 2.64, 3.35),
    "hello": ("greet_home", 0.05, 1.30),
    "sound_a": ("letter_a", 1.28, 1.88),
    "sound_c": ("letter_c", 1.02, 1.36),
    "sound_d": ("letter_d", 0.92, 1.50),
    "sound_e": ("letter_e", 1.27, 1.72),
    "sound_g": ("letter_g", 0.98, 1.40),
    "sound_h": ("letter_h", 1.12, 1.40),
    "sound_o": ("letter_o", 1.30, 1.80),
    "sound_t": ("letter_t", 1.07, 1.30),
}


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le",
                          "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def write(path, a, peak=None):
    a = np.asarray(a, np.float32)
    if peak:
        a = a / (np.abs(a).max() + 1e-9) * peak
    a = np.clip(a, -1, 1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path if path.endswith(".wav") else path + ".tmp.wav"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    if tmp != path:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-q:a", "3", path],
                       check=True)
        os.remove(tmp)


def fade(a, ms=15):
    n = min(len(a) // 2, int(SR * ms / 1000))
    a[:n] *= np.linspace(0, 1, n)
    a[-n:] *= np.linspace(1, 0, n)
    return a


def voice_clips():
    for key, (src, s, e) in CLIPS.items():
        a = load(os.path.join(VOICE, src + ".mp3"))[int(s * SR):int(e * SR)]
        pad = np.zeros(int(SR * 0.04), np.float32)
        write(os.path.join(VOICE, key + ".mp3"), np.concatenate([pad, fade(a), pad]), 0.8)


def level_voice():
    """Lift the quiet voice clips so every word is easy to hear."""
    import glob
    for path in glob.glob(os.path.join(VOICE, "*.mp3")):
        a = load(path)
        peak = np.abs(a).max()
        if peak < 0.6:
            write(path, a, 0.8)


def note(freq, dur, decay=6.0, bright=0.25):
    t = np.arange(int(SR * dur)) / SR
    env = np.exp(-t * decay) * np.minimum(1, t / 0.004)
    tone = np.sin(2 * np.pi * freq * t) + bright * np.sin(2 * np.pi * freq * 4 * t) * np.exp(-t * 20)
    return fade(tone * env, 5)


def seq(notes, step, dur=0.4, decay=7.0):
    out = np.zeros(int(SR * (step * len(notes) + dur)))
    for i, f in enumerate(notes):
        if f:
            n = note(f, dur, decay)
            o = int(SR * step * i)
            out[o:o + len(n)] += n
    return out


def sweep(f0, f1, dur):
    t = np.arange(int(SR * dur)) / SR
    f = np.linspace(f0, f1, len(t))
    return fade(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 18), 3)


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def sfx():
    rng = np.random.default_rng(3)
    noise = rng.standard_normal(int(SR * 0.28))
    page = np.convolve(noise, np.ones(30) / 30, "same") * np.hanning(len(noise))
    fx = {
        "tap": sweep(700, 900, 0.08),
        "pop": sweep(400, 900, 0.12),
        "correct": seq([hz(76), hz(79), hz(84)], 0.09, 0.45),
        "wrong": seq([hz(67), hz(64)], 0.14, 0.35, 9),
        "chest": seq([hz(m) for m in (72, 76, 79, 84, 88, 91)], 0.08, 0.6),
        "page": page,
        "locked": seq([hz(60), hz(60)], 0.12, 0.2, 14),
        "sticker": seq([hz(84), hz(88), hz(91)], 0.07, 0.5),
        "badge": seq([hz(72), hz(79), hz(84), hz(88)], 0.11, 0.6),
        "levelup": seq([hz(m) for m in (67, 72, 76, 79, 84)], 0.1, 0.7),
    }
    for name, a in fx.items():
        level = 0.35 if name in ("tap", "pop", "wrong", "locked", "page") else 0.55
        write(os.path.join(AUDIO, "sfx", name + ".wav"), a, level)


def music():
    beat = 0.5
    chords = [(48, 60, 64, 67), (45, 57, 60, 64), (41, 57, 60, 65), (43, 59, 62, 67)]
    melody = [76, 0, 79, 0, 81, 79, 76, 0, 72, 0, 76, 0, 74, 0, 72, 0,
              69, 0, 72, 0, 77, 76, 72, 0, 74, 0, 71, 0, 74, 0, 0, 0]
    length = int(SR * beat * 32)
    out = np.zeros(length + SR * 3)

    def put(m, at, dur, gain, decay):
        n = note(hz(m), dur, decay, 0.1) * gain
        o = int(SR * at)
        out[o:o + len(n)] += n

    for bar in range(8):
        c = chords[bar % 4]
        t0 = bar * 4 * beat
        put(c[0], t0, 2.0, 0.5, 2)
        for i in range(4):
            put(c[1 + i % 3], t0 + i * beat + beat / 2, 1.0, 0.25, 3)
    for i, m in enumerate(melody):
        if m:
            put(m, i * beat, 1.4, 0.4, 3)
    out[:SR * 3] += out[length:length + SR * 3]
    write(os.path.join(AUDIO, "music", "theme.ogg"), out[:length], 0.7)
    write(os.path.join(AUDIO, "music", "celebrate.ogg"),
          seq([hz(m) for m in (72, 76, 79, 84, 79, 84)], 0.12, 0.9, 4), 0.6)


if __name__ == "__main__":
    voice_clips()
    level_voice()
    sfx()
    music()
