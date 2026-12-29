"""Offline speech: faster-whisper for listening, pyttsx3 for speaking."""
import os
import queue
import time

from . import config

_models = {}


def listen(cfg):
    """Record until a pause, then transcribe on this computer."""
    import numpy as np
    import sounddevice as sd
    from faster_whisper import WhisperModel

    size = cfg["whisper_model"]
    if size not in _models:
        _models[size] = WhisperModel(size, device="cpu", compute_type="int8",
                                     download_root=str(config.model_path(cfg) / "whisper"))
    rate, block = 16000, 1600
    chunks, q = [], queue.Queue()
    with sd.InputStream(samplerate=rate, channels=1, dtype="float32", blocksize=block,
                        callback=lambda data, *a: q.put(data.copy())):
        start, silent, spoke, floor = time.time(), 0, False, None
        while time.time() - start < float(cfg["listen_seconds"]):
            chunk = q.get(timeout=2)
            chunks.append(chunk)
            level = float(np.sqrt(np.mean(chunk ** 2)))
            floor = level if floor is None else min(floor, level)
            if level > max(0.012, floor * 3):
                spoke, silent = True, 0
            else:
                silent += 1
            if (spoke and silent > 14) or (not spoke and silent > 50):
                break
    if not spoke:
        return ""
    audio = np.concatenate(chunks)[:, 0]
    segments, _ = _models[size].transcribe(audio, language=cfg["voice_language"] or None)
    return " ".join(s.text.strip() for s in segments).strip()


def speak(text):
    if os.name == "nt":
        import comtypes
        comtypes.CoInitialize()
    import pyttsx3
    engine = pyttsx3.init()
    engine.say(text[:600])
    engine.runAndWait()
