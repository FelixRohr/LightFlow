"""Audio analysis: FFT bands, kick/snare/beat detection, BPM estimation."""
from __future__ import annotations

import numpy as np

BANDS = {
    "sub_bass": (20, 60),
    "low_mid": (60, 500),
    "mid": (500, 2000),
    "high": (2000, 6000),
    "treble": (6000, 20000),
}
FFT_SIZE = 2048
GRID_HZ = 50.0
HISTORY_S = 8.0


class _Onset:
    """Adaptive-threshold onset detector on a flux stream."""

    def __init__(self, refractory: float, ratio: float = 1.6, floor: float = 0.05):
        self.refractory, self.ratio, self.floor = refractory, ratio, floor
        self.hist: list[float] = []
        self.last = -1e9

    def update(self, flux: float, now: float) -> bool:
        self.hist.append(flux)
        if len(self.hist) > 60:
            self.hist.pop(0)
        mean = sum(self.hist) / len(self.hist)
        fired = flux > mean * self.ratio + self.floor and now - self.last > self.refractory
        if fired:
            self.last = now
        return fired


class AudioAnalyzer:
    def __init__(self, samplerate: int = 44100):
        self.sr = samplerate
        self.buf = np.zeros(FFT_SIZE, dtype=np.float32)
        self.window = np.hanning(FFT_SIZE).astype(np.float32)
        self._set_bins()
        self.prev_mag = np.zeros(FFT_SIZE // 2 + 1)
        self.agc = {k: 1e-3 for k in BANDS}
        self.level_ref = 1e-3
        self.energy = 0.0
        self.kick = _Onset(0.15, 1.5, 0.08)
        self.snare = _Onset(0.15, 1.7, 0.08)
        self.beat = _Onset(0.28, 1.5, 0.08)
        self.last = {"kick": -1e9, "snare": -1e9, "beat": -1e9}
        self.flux_hist: list[tuple[float, float]] = []
        self.bpm = 0.0
        self.confidence = 0.0
        self._last_bpm_calc = 0.0

    def set_samplerate(self, sr: int) -> None:
        self.sr = sr
        self._set_bins()

    def _set_bins(self) -> None:
        self.freqs = np.fft.rfftfreq(FFT_SIZE, 1.0 / self.sr)
        self.band_idx = {k: np.where((self.freqs >= lo) & (self.freqs < hi))[0] for k, (lo, hi) in BANDS.items()}
        self.kick_idx = np.where((self.freqs >= 40) & (self.freqs < 130))[0]
        self.snare_idx = np.where((self.freqs >= 1500) & (self.freqs < 6000))[0]
        self.low_idx = np.where((self.freqs >= 20) & (self.freqs < 250))[0]
        edges = np.geomspace(30, min(16000, self.sr / 2 - 1), 33)
        self.spec_idx = [np.where((self.freqs >= edges[i]) & (self.freqs < edges[i + 1]))[0] for i in range(32)]

    def feed(self, samples: np.ndarray) -> None:
        if len(samples) == 0:
            return
        samples = samples[-FFT_SIZE:]
        self.buf = np.concatenate([self.buf, samples.astype(np.float32)])[-FFT_SIZE:]

    @staticmethod
    def _mean(mag: np.ndarray, idx: np.ndarray) -> float:
        return float(mag[idx].mean()) if len(idx) else 0.0

    def analyze(self, now: float) -> dict:
        x = self.buf * self.window
        mag = np.abs(np.fft.rfft(x)) / (FFT_SIZE / 4)
        rms = float(np.sqrt(np.mean(self.buf**2)))

        bands = {}
        for k, idx in self.band_idx.items():
            val = self._mean(mag, idx)
            self.agc[k] = max(val, self.agc[k] * 0.9995, 1e-4)
            bands[k] = min(1.0, val / self.agc[k]) if val > 2e-4 else 0.0

        self.level_ref = max(rms, self.level_ref * 0.9997, 1e-4)
        level = min(1.0, rms / self.level_ref) if rms > 1e-4 else 0.0
        self.energy += (level - self.energy) * (0.3 if level > self.energy else 0.08)

        # onset detection on log-compressed spectral flux
        comp = np.log1p(mag * 20)
        diff = np.maximum(comp - self.prev_mag, 0)
        self.prev_mag = comp
        f_kick = self._mean(diff, self.kick_idx)
        f_snare = self._mean(diff, self.snare_idx)
        f_low = self._mean(diff, self.low_idx)
        silent = rms < 1e-4
        kick = (not silent) and self.kick.update(f_kick, now)
        snare = (not silent) and self.snare.update(f_snare, now)
        beat = (not silent) and self.beat.update(f_low + 0.3 * f_kick, now)
        if kick:
            self.last["kick"] = now
        if snare:
            self.last["snare"] = now
        if beat or kick:
            self.last["beat"] = now
        self._update_bpm(now, f_low + 0.5 * float(diff.mean()))

        return {
            "bands": bands,
            "energy": self.energy,
            "level": level,
            "kick": bool(kick),
            "snare": bool(snare),
            "beat": bool(beat or kick),
            "kick_env": float(np.exp(-(now - self.last["kick"]) * 6)),
            "snare_env": float(np.exp(-(now - self.last["snare"]) * 8)),
            "beat_env": float(np.exp(-(now - self.last["beat"]) * 5)),
            "bpm": round(self.bpm, 1) if self.bpm else None,
            "confidence": round(self.confidence, 2),
            "spectrum": [round(min(1.0, self._mean(mag, i) / 0.5), 3) for i in self.spec_idx],
        }

    def _update_bpm(self, now: float, flux: float) -> None:
        self.flux_hist.append((now, flux))
        cutoff = now - HISTORY_S
        while self.flux_hist and self.flux_hist[0][0] < cutoff:
            self.flux_hist.pop(0)
        if now - self._last_bpm_calc < 0.5 or now - self.flux_hist[0][0] < 4.0:
            return
        self._last_bpm_calc = now
        ts = np.array([t for t, _ in self.flux_hist])
        fv = np.array([f for _, f in self.flux_hist])
        grid = np.arange(ts[0], ts[-1], 1.0 / GRID_HZ)
        sig = np.interp(grid, ts, fv)
        sig = sig - sig.mean()
        if sig.std() < 1e-6:
            self.confidence = 0.0
            return
        n = len(sig)
        f = np.fft.rfft(sig, 2 * n)
        acf = np.fft.irfft(f * np.conj(f))[:n]
        acf /= acf[0] + 1e-12
        lo, hi = int(GRID_HZ * 60 / 180), int(GRID_HZ * 60 / 70)
        if hi * 2 >= n:
            return
        lags = np.arange(lo, hi)
        score = acf[lags] + 0.5 * acf[lags * 2]
        best = int(lags[np.argmax(score)])
        # parabolic interpolation for sub-sample accuracy
        y0, y1, y2 = acf[best - 1], acf[best], acf[best + 1]
        denom = y0 - 2 * y1 + y2
        off = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
        bpm = 60.0 * GRID_HZ / (best + off)
        self.confidence = float(max(0.0, min(1.0, score.max())))
        self.bpm = bpm if self.bpm == 0 else self.bpm * 0.8 + bpm * 0.2


def empty_features() -> dict:
    return {
        "bands": {k: 0.0 for k in BANDS},
        "energy": 0.0, "level": 0.0, "kick": False, "snare": False, "beat": False,
        "kick_env": 0.0, "snare_env": 0.0, "beat_env": 0.0, "bpm": None, "confidence": 0.0,
        "spectrum": [0.0] * 32,
    }
