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


def record_wav(seconds: float = 8.0, on_partial=None) -> Optional[str]:
    """Record until the child stops talking, or until ``seconds`` have passed."""
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    streamed = _record_until_quiet(path, seconds, on_partial=on_partial)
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


def _record_until_quiet(path: str, seconds: float, on_partial=None) -> bool:
    """Stream the mic and stop after speech followed by a short silence."""
    import threading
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
            partial_busy = {"on": False}

            def _emit_partial(snapshot):
                if not on_partial or partial_busy["on"]:
                    return
                partial_busy["on"] = True

                def work():
                    partial_path = path + ".partial.wav"
                    try:
                        audio = np.concatenate(snapshot)
                        with wave.open(partial_path, "wb") as wav:
                            wav.setnchannels(1)
                            wav.setsampwidth(2)
                            wav.setframerate(rate)
                            wav.writeframes(audio.tobytes())
                        text = transcribe_wav(partial_path, prompt=getattr(_record_until_quiet, "prompt", None))
                        if text:
                            on_partial(text)
                    except Exception:
                        pass
                    finally:
                        partial_busy["on"] = False
                        try:
                            os.remove(partial_path)
                        except OSError:
                            pass

                threading.Thread(target=work, daemon=True).start()

            ticks = 0
            for _ in range(need):
                raw = proc.stdout.read(chunk * 2) if proc.stdout else b""
                if len(raw) < chunk * 2:
                    break
                samples = np.frombuffer(raw, dtype=np.int16)
                frames.append(samples)
                ticks += 1
                level = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
                if level > 500:
                    heard = True
                    quiet = 0
                elif heard:
                    quiet += 1
                    if quiet >= 12:  # about 1.2 s of quiet after speech
                        break
                if on_partial and heard and ticks % 15 == 0 and frames:
                    _emit_partial(list(frames))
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


def transcribe_wav(path: str, prompt: Optional[str] = None) -> Optional[str]:
    if not path or not os.path.isfile(path):
        return None
    try:
        audio = _pcm16(path)
        if audio is None or len(audio) < 1600:
            return None
        options = dict(
            language="en", beam_size=5, vad_filter=True,
            condition_on_previous_text=False,
        )
        if prompt:
            # The page is known. Biasing the listener toward those words helps
            # a young child's reading more than an open adult transcription.
            options["initial_prompt"] = prompt
        segments, _info = _model().transcribe(audio, **options)
        text = " ".join(seg.text.strip() for seg in segments).strip()
        return text or None
    except Exception:
        return None


def _listen_android(seconds: float, prefer_offline: bool = True,
                    on_partial=None) -> Optional[str]:
    """Use the tablet's own speech recognizer. Returns None if it cannot listen."""
    try:
        from jnius import autoclass, PythonJavaClass, java_method, cast
    except Exception:
        return None
    try:
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")
        RecognizerIntent = autoclass("android.speech.RecognizerIntent")
        Intent = autoclass("android.content.Intent")
        Locale = autoclass("java.util.Locale")
        Bundle = autoclass("android.os.Bundle")
    except Exception:
        return None

    result = {"text": None, "done": False}

    class Listener(PythonJavaClass):
        __javainterfaces__ = ["android/speech/RecognitionListener"]
        __javacontext__ = "app"

        @java_method("(Landroid/os/Bundle;)V")
        def onReadyForSpeech(self, params):
            pass

        @java_method("()V")
        def onBeginningOfSpeech(self):
            pass

        @java_method("(F)V")
        def onRmsChanged(self, rmsdB):
            pass

        @java_method("([B)V")
        def onBufferReceived(self, buffer):
            pass

        @java_method("()V")
        def onEndOfSpeech(self):
            pass

        @java_method("(I)V")
        def onError(self, error):
            result["done"] = True

        @java_method("(Landroid/os/Bundle;)V")
        def onResults(self, results):
            matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
            if matches and matches.size() > 0:
                result["text"] = matches.get(0)
            result["done"] = True

        @java_method("(Landroid/os/Bundle;)V")
        def onPartialResults(self, partialResults):
            matches = partialResults.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
            if matches and matches.size() > 0:
                text = matches.get(0)
                result["partial"] = text
                if on_partial and text:
                    on_partial(text)

        @java_method("(ILandroid/os/Bundle;)V")
        def onEvent(self, eventType, params):
            pass

    import time
    activity = PythonActivity.mActivity
    listener = Listener()
    result["listener"] = listener

    def start(_dt=None):
        recognizer = SpeechRecognizer.createSpeechRecognizer(activity)
        recognizer.setRecognitionListener(listener)
        intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                        RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, Locale.US.toString())
        intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
        intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, True)
        if prefer_offline:
            intent.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, True)
        recognizer.startListening(intent)
        result["recognizer"] = recognizer

    class Run(PythonJavaClass):
        __javainterfaces__ = ["java/lang/Runnable"]
        __javacontext__ = "app"

        def __init__(self, fn):
            super().__init__()
            self.fn = fn

        @java_method("()V")
        def run(self):
            self.fn()

    starter = Run(start)
    result["starter"] = starter
    activity.runOnUiThread(starter)
    deadline = time.time() + seconds + 2
    while not result["done"] and time.time() < deadline:
        time.sleep(0.1)
    recognizer = result.get("recognizer")
    if recognizer is not None:
        try:
            stopper = Run(lambda: recognizer.destroy())
            result["stopper"] = stopper
            activity.runOnUiThread(stopper)
        except Exception:
            pass
    text = result.get("text")
    return text.strip() if text else None


def _listen_ios(seconds: float, on_partial=None) -> Optional[str]:
    """Listen with the iPad speech recognizer. Returns None if it cannot listen."""
    try:
        from pyobjus import autoclass
        from pyobjus.dylib_manager import load_framework
        load_framework("/System/Library/Frameworks/Speech.framework")
        load_framework("/System/Library/Frameworks/AVFoundation.framework")
    except Exception:
        return None
    try:
        import time
        SFSpeechRecognizer = autoclass("SFSpeechRecognizer")
        SFSpeechAudioBufferRecognitionRequest = autoclass("SFSpeechAudioBufferRecognitionRequest")
        AVAudioEngine = autoclass("AVAudioEngine")
        NSLocale = autoclass("NSLocale")
        recognizer = SFSpeechRecognizer.alloc().initWithLocale_(
            NSLocale.alloc().initWithLocaleIdentifier_("en-US"))
        if recognizer is None or not recognizer.isAvailable():
            return None
        engine = AVAudioEngine.alloc().init()
        request = SFSpeechAudioBufferRecognitionRequest.alloc().init()
        request.setShouldReportPartialResults_(True)
        heard = {"text": None, "done": False}

        def handler(result, error):
            if result is not None:
                heard["text"] = result.bestTranscription().formattedString()
                if on_partial and heard["text"] and not result.isFinal():
                    on_partial(heard["text"])
                if result.isFinal():
                    heard["done"] = True
            if error is not None:
                heard["done"] = True

        task = recognizer.recognitionTaskWithRequest_resultHandler_(request, handler)
        node = engine.inputNode()
        fmt = node.outputFormatForBus_(0)

        def tap(buffer, when):
            request.appendAudioPCMBuffer_(buffer)

        node.installTapOnBus_bufferSize_format_block_(0, 1024, fmt, tap)
        engine.prepare()
        engine.startAndReturnError_(None)
        deadline = time.time() + seconds
        while not heard["done"] and time.time() < deadline:
            time.sleep(0.1)
        try:
            node.removeTapOnBus_(0)
            engine.stop()
            request.endAudio()
            if task is not None:
                task.cancel()
        except Exception:
            pass
        text = heard.get("text")
        return text.strip() if text else None
    except Exception:
        return None


def listen_once(seconds: float = 8.0, on_partial=None, prompt: Optional[str] = None) -> Optional[str]:
    try:
        from kivy.utils import platform
    except Exception:
        platform = "linux"
    if platform == "android":
        import time
        started = time.time()
        text = _listen_android(seconds, prefer_offline=True, on_partial=on_partial)
        # Some tablets have no offline speech pack. If the offline try fails
        # straight away, listen again with the tablet's normal recognizer.
        if not text and time.time() - started < 2.5:
            text = _listen_android(seconds, prefer_offline=False, on_partial=on_partial)
        return text
    if platform == "ios":
        return _listen_ios(seconds, on_partial=on_partial)
    _record_until_quiet.prompt = prompt
    path = record_wav(seconds, on_partial=on_partial)
    if not path:
        return None
    try:
        return transcribe_wav(path, prompt=prompt)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def mic_allowed() -> bool:
    """True when the tablet has already allowed the microphone."""
    try:
        from kivy.utils import platform
    except Exception:
        return True
    if platform == "ios":
        try:
            from pyobjus import autoclass
            from pyobjus.dylib_manager import load_framework
            load_framework("/System/Library/Frameworks/Speech.framework")
            load_framework("/System/Library/Frameworks/AVFoundation.framework")
            speech = autoclass("SFSpeechRecognizer").authorizationStatus()
            mic = autoclass("AVAudioSession").sharedInstance().recordPermission()
            # 3 is authorized for speech. 1735552628 is the granted mic status.
            return int(speech) == 3 and int(mic) == 1735552628
        except Exception:
            return False
    if platform != "android":
        return True
    try:
        from android.permissions import Permission, check_permission
        return bool(check_permission(Permission.RECORD_AUDIO))
    except Exception:
        return True


def request_mic(on_done=None) -> None:
    """Ask for the microphone. ``on_done`` runs after the grown-up answers."""
    try:
        from kivy.utils import platform
    except Exception:
        platform = "linux"
    if platform == "ios":
        try:
            from pyobjus import autoclass
            from pyobjus.dylib_manager import load_framework
            load_framework("/System/Library/Frameworks/Speech.framework")
            load_framework("/System/Library/Frameworks/AVFoundation.framework")

            def _speech(_status):
                session = autoclass("AVAudioSession").sharedInstance()
                session.requestRecordPermission_(lambda _granted: on_done() if on_done else None)

            autoclass("SFSpeechRecognizer").requestAuthorization_(_speech)
            return
        except Exception:
            if on_done:
                on_done()
            return
    try:
        from android.permissions import Permission, request_permissions

        def _answered(*_args):
            if on_done:
                on_done()

        request_permissions([Permission.RECORD_AUDIO], _answered)
    except Exception:
        if on_done:
            on_done()


def listener_ready() -> bool:
    """True when this device can record and turn speech into words."""
    try:
        from kivy.utils import platform
    except Exception:
        platform = "linux"
    if platform == "android":
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            recognizer = autoclass("android.speech.SpeechRecognizer")
            return bool(recognizer.isRecognitionAvailable(activity))
        except Exception:
            return False
    if platform == "ios":
        try:
            from pyobjus import autoclass
            from pyobjus.dylib_manager import load_framework
            load_framework("/System/Library/Frameworks/Speech.framework")
            recognizer = autoclass("SFSpeechRecognizer").alloc().init()
            return bool(recognizer and recognizer.isAvailable())
        except Exception:
            return False
    if not shutil_which("ffmpeg"):
        return False
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def shutil_which(name: str) -> bool:
    from shutil import which
    return bool(which(name))
