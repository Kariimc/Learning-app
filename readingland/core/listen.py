"""Microphone capture and offline speech-to-text for the read-aloud check.

Recording uses ffmpeg when a microphone is present. The take stops shortly
after the child finishes speaking, instead of always waiting out the full
window. Transcription prefers the more accurate small.en model and falls
back to tiny.en. Audio is decoded here so a mismatched PyAV build cannot
swallow the reading. A missing microphone or model returns a clear failure
so the rest of the lesson can continue.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import wave
from typing import Optional

_MODEL = None
_MODEL_NAME = None


def record_wav(seconds: float = 8.0) -> Optional[str]:
    """Record until the child stops talking, or until ``seconds`` have passed."""
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    streamed = _record_until_quiet(path, seconds)
    if streamed:
        return path
    commands = [
        ["ffmpeg", "-y", "-f", "pulse", "-i", "default", "-t", str(seconds),
         "-ac", "1", "-ar", "16000", path],
        ["ffmpeg", "-y", "-f", "alsa", "-i", "default", "-t", str(seconds),
         "-ac", "1", "-ar", "16000", path],
    ]
    for cmd in commands:
        try:
            subprocess.run(cmd, check=True, timeout=seconds + 4,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.getsize(path) > 1000:
                return path
        except Exception:
            continue
    try:
        os.remove(path)
    except OSError:
        pass
    return None


def _record_until_quiet(path: str, seconds: float) -> bool:
    """Stream the mic and stop after speech followed by a short silence."""
    import numpy as np

    sources = [
        ["ffmpeg", "-f", "pulse", "-i", "default", "-ac", "1", "-ar", "16000",
         "-f", "s16le", "-"],
        ["ffmpeg", "-f", "alsa", "-i", "default", "-ac", "1", "-ar", "16000",
         "-f", "s16le", "-"],
    ]
    for cmd in sources:
        proc = None
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            rate = 16000
            chunk = rate // 10  # 100 ms
            need = int(seconds * 10)
            frames = []
            heard = False
            quiet = 0
            for _ in range(need):
                raw = proc.stdout.read(chunk * 2) if proc.stdout else b""
                if len(raw) < chunk * 2:
                    break
                samples = np.frombuffer(raw, dtype=np.int16)
                frames.append(samples)
                level = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
                if level > 500:
                    heard = True
                    quiet = 0
                elif heard:
                    quiet += 1
                    if quiet >= 12:  # about 1.2 s of quiet after speech
                        break
            if proc.poll() is None:
                proc.kill()
            if not frames:
                continue
            audio = np.concatenate(frames)
            if audio.size < rate // 5:
                continue
            with wave.open(path, "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(rate)
                wav.writeframes(audio.tobytes())
            if os.path.getsize(path) > 1000:
                return True
        except Exception:
            if proc and proc.poll() is None:
                proc.kill()
            continue
    return False


def _pcm16(path: str):
    """Return mono float32 samples at 16 kHz, or None if the file cannot be read."""
    import numpy as np

    with wave.open(path, "rb") as wav:
        channels = wav.getnchannels()
        width = wav.getsampwidth()
        rate = wav.getframerate()
        frames = wav.readframes(wav.getnframes())
    if width != 2 or not frames:
        return None
    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    if rate != 16000 and len(audio):
        duration = len(audio) / float(rate)
        target = max(1, int(duration * 16000))
        source_x = np.linspace(0.0, 1.0, num=len(audio), endpoint=False)
        target_x = np.linspace(0.0, 1.0, num=target, endpoint=False)
        audio = np.interp(target_x, source_x, audio).astype(np.float32)
    return audio


def _model():
    global _MODEL, _MODEL_NAME
    if _MODEL is None:
        from faster_whisper import WhisperModel
        last_error = None
        for name in ("small.en", "tiny.en"):
            try:
                _MODEL = WhisperModel(name, device="cpu", compute_type="int8")
                _MODEL_NAME = name
                break
            except Exception as exc:  # noqa: BLE001
                last_error = exc
        if _MODEL is None:
            raise last_error or RuntimeError("speech model unavailable")
    return _MODEL


def transcribe_wav(path: str) -> Optional[str]:
    if not path or not os.path.isfile(path):
        return None
    try:
        audio = _pcm16(path)
        if audio is None or len(audio) < 1600:
            return None
        segments, _info = _model().transcribe(
            audio, language="en", beam_size=5, vad_filter=True,
            condition_on_previous_text=False,
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()
        return text or None
    except Exception:
        return None


def listen_once(seconds: float = 8.0) -> Optional[str]:
    path = record_wav(seconds)
    if not path:
        return None
    try:
        return transcribe_wav(path)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def listener_ready() -> bool:
    """True when a speech model can be imported. The mic is checked when listening."""
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False
