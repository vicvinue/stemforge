"""Análisis y procesado de audio para el mezclador: tempo (BPM + pulsos) y transposición.

- Tempo: librosa (ya viene con audio-separator: no es una dependencia nueva). Los pulsos que
  detecta sirven para el metrónomo del mezclador, que así sigue las variaciones de tempo.
- Transposición: ffmpeg (asetrate + atempo) cambia el tono sin cambiar la duración.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

ANALYSIS_SR = 22050
HOP = 256                  # resolución fina: con 512 el tempo se cuantiza demasiado
MAX_SEMITONES = 5
# atempo adelanta la señal unos 20 ms (y algo más cuanto más se sube el tono): se compensa
# para que una pista transpuesta siga en sincronía con las que no se transponen (batería).
_LATENCY_MS = 21.2
_LATENCY_MS_PER_SEMITONE = 1.15


def load_mono(paths: list[Path], sr: int = ANALYSIS_SR) -> np.ndarray:
    """Suma varias pistas (alineadas al inicio) en mono a `sr` Hz."""
    import librosa

    total: np.ndarray | None = None
    for p in paths:
        y, _ = librosa.load(str(p), sr=sr, mono=True)
        if total is None:
            total = y.astype(np.float32)
        else:
            if len(y) > len(total):
                total, y = y.astype(np.float32), total
            total[: len(y)] += y
    if total is None:
        raise ValueError("No hay audio para analizar")
    return total


def estimate_tempo(y: np.ndarray, sr: int = ANALYSIS_SR) -> dict:
    """Devuelve {"bpm": float, "beats": [segundos]} o {"bpm": None, "beats": []} si no hay pulso."""
    import librosa

    if y.size < sr * 3 or not np.any(np.abs(y) > 1e-4):
        return {"bpm": None, "beats": []}
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=HOP, units="time")
    beats = np.asarray(beats, dtype=float)
    first = float(np.atleast_1d(tempo)[0]) if np.size(tempo) else 0.0
    if len(beats) < 8:
        return {"bpm": round(first, 2) if first > 0 else None, "beats": [round(b, 3) for b in beats]}
    # El tempo de librosa sale de una rejilla gruesa: se afina con los pulsos.
    # Regresión (periodo medio) si es coherente con la mediana; si no (pulsos perdidos), la mediana.
    median = 60.0 / float(np.median(np.diff(beats)))
    slope = float(np.polyfit(np.arange(len(beats)), beats, 1)[0])
    reg = 60.0 / slope if slope > 0 else median
    bpm = reg if abs(reg - median) / median < 0.04 else median
    return {"bpm": round(bpm, 2), "beats": [round(float(b), 3) for b in beats]}


def analyze_tempo(paths: list[Path]) -> dict:
    return estimate_tempo(load_mono(paths))


def pitch_ratio(semitones: int) -> float:
    return 2.0 ** (semitones / 12.0)


def pitch_filter(semitones: int, sample_rate: int) -> str:
    """Filtro de ffmpeg que transpone `semitones` sin cambiar el tempo."""
    if not -MAX_SEMITONES <= semitones <= MAX_SEMITONES:
        raise ValueError(f"La transposición va de -{MAX_SEMITONES} a +{MAX_SEMITONES} semitonos")
    if semitones == 0:
        return f"aresample={sample_rate}"
    r = pitch_ratio(semitones)
    delay = _LATENCY_MS + _LATENCY_MS_PER_SEMITONE * semitones
    return (f"asetrate={sample_rate * r:.4f},aresample={sample_rate},atempo={1 / r:.6f},"
            f"adelay={delay:.1f}ms:all=1")


def render(src: Path, dst: Path, semitones: int = 0) -> Path:
    """Escribe `dst` (WAV 24 bits) transpuesto `semitones`. Con 0 solo convierte a WAV."""
    import soundfile as sf

    from .engine import ffmpeg_bin

    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        sr = int(sf.info(str(src)).samplerate)
    except Exception:  # formato que libsndfile no lee (m4a, opus…): primero a WAV, luego se transpone
        if semitones == 0:
            sr = 44100
        else:
            plain = dst.with_name(dst.stem + ".src.wav")
            try:
                return render(render(src, plain, 0), dst, semitones)
            finally:
                plain.unlink(missing_ok=True)
    tmp = dst.with_name(dst.stem + ".part.wav")
    cmd = [ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-vn",
           "-af", pitch_filter(semitones, sr), "-ar", str(sr), "-c:a", "pcm_s24le", str(tmp)]
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg falló: {proc.stderr.strip()[-400:]}")
    tmp.replace(dst)
    return dst


def decode(src: Path, dst: Path, sample_rate: int) -> Path:
    """Convierte cualquier audio a WAV float32 a `sample_rate` Hz (para mezclarlo con numpy)."""
    from .engine import ffmpeg_bin

    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-vn",
           "-ar", str(sample_rate), "-c:a", "pcm_f32le", str(dst)]
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode != 0:
        dst.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg falló: {proc.stderr.strip()[-400:]}")
    return dst


# --------------------------------------------------------------------------- metrónomo
METRONOME_KEY = "metronome"
METRONOME_LABEL = "Metrónomo"
_CLICK_FREQ = 1760.0
_CLICK_SECONDS = 0.04
_CLICK_DECAY = 0.007
_CLICK_GAIN = 0.55
ACCENT_FREQ = 2349.0           # primer clic de cada compás de la cuenta previa (más agudo)
COUNT_IN_CLICKS = 8            # cuenta previa: 2 compases de 4


def click_wave(sr: int = 44100, freq: float = _CLICK_FREQ) -> np.ndarray:
    """Un clic (mono, float32). La interfaz genera exactamente el mismo en Web Audio."""
    t = np.arange(int(round(_CLICK_SECONDS * sr))) / sr
    return (_CLICK_GAIN * np.sin(2 * np.pi * freq * t) * np.exp(-t / _CLICK_DECAY)).astype(np.float32)


def count_in(beats: list[float], bpm: float | None, clicks: int = COUNT_IN_CLICKS) -> dict | None:
    """Cuenta previa de `clicks` pulsos antes de la canción, al tempo de su comienzo.

    El pulso siguiente a la cuenta cae en el primer pulso detectado. Si la cuenta empezaría antes del
    inicio del audio, la canción se desplaza `preroll` segundos. Devuelve tiempos en la línea de tiempo
    con la cuenta (canción desde `preroll`), o None si no se conoce el tempo.
    """
    beats = [float(b) for b in beats or []]
    if len(beats) >= 2:
        n = min(4, len(beats) - 1)
        period = (beats[n] - beats[0]) / n
    elif bpm:
        period = 60.0 / float(bpm)
    else:
        return None
    if not period or period <= 0:
        return None
    first = beats[0] if beats else 0.0
    times = [first - k * period for k in range(clicks, 0, -1)]
    pre = max(0.0, -times[0])
    return {"preroll": round(pre, 4), "period": round(period, 5), "clicks": [round(t + pre, 4) for t in times]}


def count_in_signal(plan: dict, sr: int = 44100) -> np.ndarray:
    """Los clics de la cuenta (mono), desde el inicio de la línea de tiempo hasta el último clic."""
    normal, accent = click_wave(sr), click_wave(sr, ACCENT_FREQ)
    out = np.zeros(int(round(plan["clicks"][-1] * sr)) + len(normal), dtype=np.float32)
    for k, t in enumerate(plan["clicks"]):
        i, c = int(round(t * sr)), accent if k % 4 == 0 else normal
        out[i:i + len(c)] += c
    return out


def metronome_signal(beats: list[float], duration: float, sr: int = 44100) -> np.ndarray:
    """Pista de clics (mono, float32) con un clic en cada pulso, del largo de la canción."""
    length = max(1, int(round(duration * sr)))
    out = np.zeros(length, dtype=np.float32)
    click = click_wave(sr)
    n = len(click)
    for b in beats:
        i = int(round(float(b) * sr))
        if 0 <= i < length:
            end = min(length, i + n)
            out[i:end] += click[: end - i]
    return out


def write_metronome(beats: list[float], duration: float, dst: Path, fmt: str = "wav",
                    mp3_bitrate: str = "320k", sr: int = 44100) -> Path:
    """Escribe el metrónomo en `dst` (wav 24 bits, flac o mp3, según `fmt`)."""
    import soundfile as sf

    from .engine import export

    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.stem + ".metro.part.wav")
    try:
        sf.write(str(tmp), metronome_signal(beats, duration, sr), sr, subtype="FLOAT")
        part = dst.with_name(dst.stem + ".part" + dst.suffix)
        export(tmp, part, fmt, mp3_bitrate)
        part.replace(dst)
    finally:
        tmp.unlink(missing_ok=True)
    return dst
