"""Acoustic signal preprocessing and loom anomaly detection using NumPy & Python wave."""

import io
import math
import wave
from typing import Any, Dict, List
import numpy as np


def generate_sample_loom_wav(kind: str = "normal", duration_sec: float = 2.0, sample_rate: int = 16000) -> bytes:
    """Generate a realistic synthetic handloom WAV sample ('normal' or 'anomaly') for testing."""
    t = np.linspace(0, duration_sec, int(sample_rate * duration_sec), endpoint=False)
    signal = np.zeros_like(t)

    # Periodic shuttle & reed beats (~2.5 beats/sec)
    beat_times = np.arange(0.2, duration_sec, 0.4)
    for bt in beat_times:
        env = np.exp(-35.0 * np.maximum(0.0, t - bt)) * (t >= bt)
        signal += 0.45 * env * np.sin(2 * np.pi * 240.0 * t)

    if kind == "anomaly":
        # Inject sharp high-frequency metallic snag/thread-snap spikes & irregular rattle
        for spike_t in (0.68, 1.32, 1.61):
            env = np.exp(-85.0 * np.maximum(0.0, t - spike_t)) * (t >= spike_t)
            signal += 0.95 * env * np.sin(2 * np.pi * 2650.0 * t)
        rng = np.random.default_rng(42)
        signal += 0.08 * rng.standard_normal(len(t))
    else:
        rng = np.random.default_rng(7)
        signal += 0.015 * rng.standard_normal(len(t))

    signal = np.clip(signal, -0.98, 0.98)
    pcm = (signal * 32767.0).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def analyze_loom_audio_wav(wav_bytes: bytes) -> Dict[str, Any]:
    """
    Preprocess a WAV audio recording and compute acoustic features:
    - RMS amplitude, Peak-to-RMS Crest Factor, Zero-Crossing Rate, High-Freq Energy Ratio.
    Classifies loom health as Normal Rhythm, Shuttle/Reed Impact Anomaly, or Warp Tension Spike.
    """
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
    except wave.Error as exc:
        raise ValueError(f"Unsupported or corrupted WAV file: {exc}")

    if n_frames == 0:
        raise ValueError("Uploaded WAV file contains zero audio frames.")

    if sampwidth == 2:
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 1:
        samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 4:
        samples = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth * 8}-bit")

    if n_channels > 1:
        samples = samples.reshape(-1, n_channels).mean(axis=1)

    duration_sec = round(len(samples) / float(framerate), 2)
    rms = float(np.sqrt(np.mean(samples ** 2)))
    peak = float(np.max(np.abs(samples)))
    crest_factor = peak / max(rms, 1e-6)

    # Zero-crossing rate
    zcr = float(np.mean(np.abs(np.diff(np.signbit(samples)))))

    # FFT spectral distribution
    n_fft = min(len(samples), 16384)
    spectrum = np.abs(np.fft.rfft(samples[:n_fft]))
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / framerate)
    total_energy = float(np.sum(spectrum ** 2)) + 1e-9
    high_freq_mask = freqs >= 1500.0
    high_freq_ratio = float(np.sum((spectrum[high_freq_mask]) ** 2)) / total_energy

    # Frame-level energy irregularity (coefficient of variation across 50ms windows)
    win = max(1, int(0.05 * framerate))
    usable = (len(samples) // win) * win
    frame_rms = np.sqrt(np.mean(samples[:usable].reshape(-1, win) ** 2, axis=1)) if usable >= win else np.array([rms])
    energy_cv = float(np.std(frame_rms) / max(float(np.mean(frame_rms)), 1e-6))

    # Rule-based acoustic anomaly classification calibrated on physical signal features
    anomalies: List[str] = []
    if high_freq_ratio > 0.25:
        anomalies.append("High-frequency metallic/snap resonance")
    if crest_factor > 8.0 and peak > 0.65:
        anomalies.append("Sharp impulsive peak spike")
    if zcr > 0.48:
        anomalies.append("Elevated friction / chatter")

    if high_freq_ratio > 0.25 and peak > 0.60:
        anomaly_detected = True
        condition = "Warp Thread / Shuttle Snag Anomaly"
        confidence = min(0.96, round(0.70 + 0.4 * high_freq_ratio, 2))
        guidance = "Stop shuttle immediately, inspect warp yarn tension near the reed, and clear any tangled weft."
        guidance_te = "వెంటనే షటిల్ ఆపి, రీడ్ వద్ద వార్ప్ దారం టెన్షన్ మరియు చిక్కులను సరిచూడండి."
    elif len(anomalies) >= 2 or (energy_cv > 1.65 and peak > 0.75):
        anomaly_detected = True
        condition = "Irregular Reed / Beat Rhythm Detected"
        confidence = min(0.91, round(0.65 + 0.12 * len(anomalies), 2))
        guidance = "Check reed alignment and sley bolts; uneven beat force may cause weft density defects."
        guidance_te = "రీడ్ అమరిక మరియు బోల్ట్‌లను తనిఖీ చేయండి; అసమాన దెబ్బ వస్త్రంలో లోపానికి దారితీయవచ్చు."
    else:
        anomaly_detected = False
        condition = "Normal Loom Rhythm"
        confidence = round(max(0.75, min(0.95, 0.94 - high_freq_ratio * 0.4)), 2)
        guidance = "Acoustic rhythm is steady. Continue weaving at current shuttle cadence."
        guidance_te = "మగ్గం శబ్దం స్థిరంగా ఉంది. ప్రస్తుత వేగంతో నేతను కొనసాగించవచ్చు."

    return {
        "anomaly_detected": anomaly_detected,
        "condition_label": condition,
        "confidence": confidence,
        "guidance": guidance,
        "guidance_te": guidance_te,
        "metrics": {
            "duration_sec": duration_sec,
            "sample_rate_hz": framerate,
            "rms_level": round(rms, 4),
            "peak_level": round(peak, 4),
            "crest_factor": round(crest_factor, 2),
            "zero_crossing_rate": round(zcr, 4),
            "high_freq_energy_ratio": round(high_freq_ratio, 4),
            "frame_energy_cv": round(energy_cv, 3),
        },
    }
