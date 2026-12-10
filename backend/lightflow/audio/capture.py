"""Audio input. The device is always chosen by the user, never automatically."""
from __future__ import annotations

import threading
import time
from collections import deque

import numpy as np

try:  # PortAudio talks to ALSA, PulseAudio and PipeWire (through their ALSA/Pulse layers)
    import sounddevice as sd
except Exception:  # pragma: no cover - missing libportaudio
    sd = None

DEMO_ID = "demo:synthetic"


def list_devices() -> list[dict]:
    devices = [{"id": DEMO_ID, "name": "Demo signal (synthetic 124 BPM)", "api": "internal", "channels": 1, "samplerate": 44100}]
    if sd is None:
        return devices
    try:
        apis = sd.query_hostapis()
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] > 0:
                api = apis[d["hostapi"]]["name"]
                devices.append(
                    {
                        "id": f"{api}:{d['name']}",
                        "index": i,
                        "name": d["name"],
                        "api": api,
                        "channels": d["max_input_channels"],
                        "samplerate": int(d["default_samplerate"]),
                    }
                )
    except Exception:  # pragma: no cover
        pass
    return devices


class DemoSource:
    """Deterministic 124 BPM house loop for testing without hardware."""

    samplerate = 44100

    def __init__(self, bpm: float = 124.0):
        self.bpm = bpm
        self.t0 = time.monotonic()
        self.pos = 0
        self.rng = np.random.default_rng(1)

    def read_new(self) -> np.ndarray:
        n = int((time.monotonic() - self.t0) * self.samplerate) - self.pos
        n = max(0, min(n, self.samplerate))
        out = self.render(self.pos, n)
        self.pos += n
        return out

    def render(self, start: int, n: int) -> np.ndarray:
        sr = self.samplerate
        t = (np.arange(start, start + n)) / sr
        beat = 60.0 / self.bpm
        ph = t % beat
        kick = np.sin(2 * np.pi * (50 * ph + 70 * (1 - np.exp(-ph * 30)) / 30)) * np.exp(-ph * 18)
        bar_ph = t % (beat * 2)
        snare_t = (bar_ph - beat) % (beat * 2)
        snare = self.rng.standard_normal(n) * np.exp(-snare_t * 20) * (bar_ph >= beat) * 0.5
        hat_ph = (t + beat / 4) % (beat / 2)
        hat = self.rng.standard_normal(n) * np.exp(-hat_ph * 90) * 0.12
        return (0.8 * kick + snare + hat).astype(np.float32)


class AudioCapture:
    def __init__(self):
        self.lock = threading.Lock()
        self.chunks: deque[np.ndarray] = deque(maxlen=256)
        self.stream = None
        self.demo: DemoSource | None = None
        self.device_id: str | None = None
        self.samplerate = 44100
        self.error: str | None = None

    @property
    def running(self) -> bool:
        return self.demo is not None or self.stream is not None

    def start(self, device_id: str) -> None:
        self.stop()
        self.error = None
        self.device_id = device_id
        if device_id == DEMO_ID:
            self.demo = DemoSource()
            self.samplerate = DemoSource.samplerate
            return
        if sd is None:
            self.error = "PortAudio (sounddevice) is not available"
            return
        match = next((d for d in list_devices() if d["id"] == device_id), None)
        if match is None:
            self.error = "Selected audio device not found"
            return
        try:
            self.samplerate = match["samplerate"]
            self.stream = sd.InputStream(
                device=match["index"],
                channels=min(2, match["channels"]),
                samplerate=self.samplerate,
                blocksize=512,
                dtype="float32",
                callback=self._callback,
            )
            self.stream.start()
        except Exception as exc:
            self.stream = None
            self.error = str(exc)

    def _callback(self, indata, frames, time_info, status) -> None:  # audio thread
        mono = indata.mean(axis=1).copy()
        with self.lock:
            self.chunks.append(mono)

    def stop(self) -> None:
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:  # pragma: no cover
                pass
        self.stream = None
        self.demo = None
        with self.lock:
            self.chunks.clear()

    def read_new(self) -> np.ndarray:
        if self.demo is not None:
            return self.demo.read_new()
        with self.lock:
            if not self.chunks:
                return np.zeros(0, dtype=np.float32)
            data = np.concatenate(list(self.chunks))
            self.chunks.clear()
        return data
