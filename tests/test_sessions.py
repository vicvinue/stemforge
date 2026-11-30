"""Mezclador: abrir carpetas con pistas, tempo (BPM) y transposición."""
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from stemforge import analysis, sessions

SR = 44100


def _clicks(path: Path, bpm: float, secs: float = 20.0, freq: float = 440.0, start: float = 0.5) -> list[float]:
    """Pista de clics a `bpm` (cada clic es un tono corto de `freq` Hz). Devuelve los tiempos."""
    y = np.zeros(int(SR * secs), dtype=np.float32)
    n = int(0.03 * SR)
    env = np.sin(2 * np.pi * freq * np.arange(n) / SR) * np.exp(-np.arange(n) / SR / 0.008)
    times = list(np.arange(start, secs - 0.5, 60.0 / bpm))
    for t in times:
        i = int(t * SR)
        y[i:i + n] += env.astype(np.float32)
    sf.write(str(path), np.stack([y, y], 1), SR, subtype="FLOAT")
    return times


def _onsets(y: np.ndarray, times: list[float]) -> np.ndarray:
    env, out = np.abs(y), []
    for t in times:
        a = int((t - 0.1) * SR)
        seg = env[a:a + int(0.2 * SR)]
        out.append((a + np.argmax(seg > 0.3 * seg.max())) / SR)
    return np.array(out)


def _touch_audio(path: Path, secs: float = 1.0) -> Path:
    sf.write(str(path), np.zeros((int(SR * secs), 2), dtype=np.float32), SR)
    return path


# ------------------------------------------------------------------------- carpetas
@pytest.mark.parametrize("name,key,label", [
    ("Canción - Voz.wav", "vocals", "Voz"),
    ("Canción - Batería.flac", "drums", "Batería"),
    ("Canción - Hi-Hat.wav", "hihat", "Hi-Hat"),
    ("Canción - Mezcla (Voz + Bajo).mp3", "mezcla", "Mezcla (Voz + Bajo)"),
    ("guitar.wav", "guitar", "Guitarra"),
    ("01 Coros extra.wav", "x-01_coros_extra", "01 Coros extra"),
    ("Canción - Metrónomo.flac", "metronome", "Metrónomo"),
])
def test_identify(name, key, label):
    assert sessions.identify(Path(name)) == (key, label)


def test_folder_with_metadata_dedupes_formats_and_keeps_extra_tracks(tmp_path):
    for name in ("S - Voz.wav", "S - Voz.mp3", "S - Batería.wav", "S - Bajo.wav", "S - Instrumental.wav",
                 "S - Mezcla (Voz + Batería).mp3", "Coros.wav"):
        _touch_audio(tmp_path / name)
    (tmp_path / "notas.txt").write_text("no es audio")
    (tmp_path / ".oculto.wav").write_bytes(b"")
    (tmp_path / "sub").mkdir()
    _touch_audio(tmp_path / "sub" / "S - Otros.wav")                  # sin subcarpetas
    (tmp_path / "stemforge.json").write_text(json.dumps({
        "stems": {"vocals": "S - Voz.wav", "drums": "S - Batería.wav"}, "bpm": 120.0, "beats": [0.5, 1.0]}))

    s = sessions.session_from_folder(tmp_path)
    by_key = {t.key: t for t in s.tracks}
    # Con el tempo conocido se crea el metrónomo en la carpeta (formato del json; aquí no hay: WAV)
    assert [t.key for t in s.tracks] == ["vocals", "instrumental", "drums", "bass", "x-coros", "mezcla", "metronome"]
    assert (tmp_path / "S - Metrónomo.wav").is_file() and not by_key["metronome"].pitched
    assert json.loads((tmp_path / "stemforge.json").read_text())["stems"]["metronome"] == "S - Metrónomo.wav"
    assert by_key["vocals"].path.name == "S - Voz.wav"               # el del json, no el MP3
    assert by_key["mezcla"].label == "Mezcla (Voz + Batería)"
    assert not by_key["drums"].pitched and by_key["vocals"].pitched
    assert s.bpm == 120.0 and s.beats == [0.5, 1.0] and s.tempo_state == "done"
    # El tempo se calcula con lo que suena por defecto: sin instrumental ni mezcla (duplicarían)
    assert {p.name for p in s.tempo_sources()} == {"S - Voz.wav", "S - Batería.wav", "S - Bajo.wav", "Coros.wav"}


def test_folder_without_metadata_needs_tempo(tmp_path):
    _touch_audio(tmp_path / "a - Voz.wav")
    s = sessions.session_from_folder(tmp_path)
    assert s.tempo_state == "pending" and s.bpm is None


def test_folder_errors(tmp_path):
    with pytest.raises(FileNotFoundError):
        sessions.session_from_folder(tmp_path / "no-existe")
    (tmp_path / "x.txt").write_text("hola")
    with pytest.raises(ValueError):
        sessions.session_from_folder(tmp_path)


def test_folder_track_limit(tmp_path):
    for i in range(sessions.MAX_TRACKS + 3):
        _touch_audio(tmp_path / f"pista {i:02d}.wav", secs=0.1)
    s = sessions.session_from_folder(tmp_path)
    assert len(s.tracks) == sessions.MAX_TRACKS and len(s.skipped) == 3


def test_store_keeps_one_session_and_tempo_is_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    folder = tmp_path / "song"
    folder.mkdir()
    _clicks(folder / "S - Batería.wav", 100, secs=12)
    (folder / "stemforge.json").write_text(json.dumps({"stems": {"drums": "S - Batería.wav"}}))
    store = sessions.SessionStore()
    first = store.add(sessions.session_from_folder(folder))
    first._analyze()                                                 # lo mismo que hace el hilo
    assert abs(first.bpm - 100) < 1.5 and first.tempo_state == "done"
    meta = json.loads((folder / "stemforge.json").read_text())
    assert meta["bpm"] == first.bpm and meta["beats"]
    assert meta["stems"] == {"drums": "S - Batería.wav", "metronome": "S - Metrónomo.wav"}   # se conserva lo demás
    assert first.tempo()["metronome"]["key"] == "metronome"
    # El metrónomo marca los pulsos detectados, del largo de la canción
    m, sr = sf.read(str(folder / "S - Metrónomo.wav"), dtype="float32")
    assert abs(len(m) - 12 * SR) < SR * 0.01
    hits = np.flatnonzero(np.abs(m if m.ndim == 1 else m[:, 0]) > 0.2)
    starts = hits[np.insert(np.diff(hits) > SR * 0.1, 0, True)] / SR
    assert len(starts) == len(first.beats) and np.allclose(starts, first.beats, atol=0.01)
    second = store.add(sessions.session_from_folder(folder))
    assert store.get(first.id) is None and store.get(second.id) is second
    assert second.tempo_state == "done" and second.bpm == first.bpm      # ya no se recalcula
    assert [t.key for t in second.tracks] == ["drums", "metronome"]      # ni se duplica el metrónomo
    assert second.tempo_sources() == [folder / "S - Batería.wav"]        # el metrónomo no cuenta


# ---------------------------------------------------------------------------- tempo
@pytest.mark.parametrize("bpm", [87.0, 110.0, 128.0])
def test_estimate_tempo(tmp_path, bpm):
    _clicks(tmp_path / "c.wav", bpm, secs=25)
    res = analysis.analyze_tempo([tmp_path / "c.wav"])
    assert abs(res["bpm"] - bpm) < 1.0
    assert len(res["beats"]) > 20


def test_estimate_tempo_silence():
    assert analysis.estimate_tempo(np.zeros(analysis.ANALYSIS_SR * 10, dtype=np.float32)) == {"bpm": None, "beats": []}


# ---------------------------------------------------------------------- transposición
def test_pitch_filter_limits():
    assert analysis.pitch_filter(0, SR) == f"aresample={SR}"
    with pytest.raises(ValueError):
        analysis.pitch_filter(6, SR)
    with pytest.raises(ValueError):
        analysis.pitch_filter(-6, SR)


@pytest.mark.parametrize("semitones", [-5, -2, 3, 5])
def test_pitch_shift_keeps_tempo_and_sync(tmp_path, semitones):
    times = _clicks(tmp_path / "c.wav", 120, secs=10)
    out = analysis.render(tmp_path / "c.wav", tmp_path / "o.wav", semitones)
    y, sr = sf.read(str(out), dtype="float32")
    assert sr == SR
    assert abs(len(y) - SR * 10) < SR * 0.06                          # misma duración
    drift = (_onsets(y[:, 0], times) - np.array(times)) * 1000
    assert abs(drift.mean()) < 8 and np.abs(drift).max() < 20         # sigue en sincronía (ms)
    # Tono: el pico del espectro de un clic se mueve `semitones`
    i = int(times[3] * SR)
    spec = np.abs(np.fft.rfft(y[i:i + 1024, 0] * np.hanning(1024), 1 << 15))
    f = np.argmax(spec) * SR / (1 << 15)
    assert abs(12 * np.log2(f / 440.0) - semitones) < 0.35


def test_session_audio_file_cache_and_unpitched(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    _clicks(tmp_path / "S - Voz.wav", 120, secs=4)
    _clicks(tmp_path / "S - Batería.wav", 120, secs=4)
    s = sessions.session_from_folder(tmp_path)
    assert s.audio_file("vocals", 0) == tmp_path / "S - Voz.wav"      # original, sin convertir
    shifted = s.audio_file("vocals", 2)
    assert shifted.parent == tmp_path / "pitch" / s.id and shifted.is_file()
    mtime = shifted.stat().st_mtime_ns
    assert s.audio_file("vocals", 2).stat().st_mtime_ns == mtime     # en caché
    assert s.audio_file("drums", 4) == tmp_path / "S - Batería.wav"   # la batería no se transpone
    with pytest.raises(FileNotFoundError):
        s.audio_file("nope", 0)


def test_metronome_falls_back_to_cache_when_folder_is_read_only(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    folder = tmp_path / "song"
    folder.mkdir()
    _touch_audio(folder / "S - Voz.wav", secs=3)
    s = sessions.Session("abc", "S", folder, [sessions.Track("vocals", "Voz", folder / "S - Voz.wav")], "folder",
                         bpm=120.0, beats=[0.5, 1.0, 1.5])
    real = analysis.write_metronome

    def fail_in_folder(beats, duration, dst, *a, **kw):
        if dst.parent == folder:
            raise PermissionError("solo lectura")
        return real(beats, duration, dst, *a, **kw)

    monkeypatch.setattr(analysis, "write_metronome", fail_in_folder)
    track = s.ensure_metronome()
    assert track.path.parent == tmp_path / "pitch" / "abc" and track.path.is_file()
    assert not list(folder.glob("*Metr*"))


def test_export_transposed(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    folder = tmp_path / "song"
    folder.mkdir()
    _clicks(folder / "S - Voz.wav", 120, secs=4)
    _clicks(folder / "S - Batería.wav", 120, secs=4)
    import subprocess
    from stemforge.engine import ffmpeg_bin
    subprocess.run([ffmpeg_bin(), "-loglevel", "error", "-y", "-i", str(folder / "S - Voz.wav"),
                    str(folder / "S - Bajo.mp3")], check=True)
    (folder / "stemforge.json").write_text(json.dumps({"stems": {"vocals": "S - Voz.wav"}, "format": "wav",
                                                       "bpm": 120.0, "beats": [0.5, 1.0, 1.5, 2.0]}))
    s = sessions.session_from_folder(folder)
    with pytest.raises(ValueError):
        s.export_transposed(0)
    res = s.export_transposed(2)
    out = Path(res["folder"])
    assert out == folder / "Tono +2 semitonos" and res["name"] == "Tono +2 semitonos"
    assert sorted(p.name for p in out.iterdir()) == sorted([
        "S - Voz (+2).wav", "S - Bajo (+2).mp3",           # con tono: transpuestas, mismo formato
        "S - Batería.wav", "S - Metrónomo.wav",             # sin tono: copias exactas
        "stemforge.json"])
    assert (out / "S - Batería.wav").read_bytes() == (folder / "S - Batería.wav").read_bytes()
    assert sf.info(str(out / "S - Voz (+2).wav")).subtype == "PCM_24"
    meta = json.loads((out / "stemforge.json").read_text())
    assert meta["transpose"] == 2 and meta["bpm"] == 120.0 and meta["stems"]["vocals"] == "S - Voz (+2).wav"
    # La versión guardada se abre como cualquier carpeta, con sus pistas reconocidas
    again = sessions.session_from_folder(out)
    assert {t.key for t in again.tracks} == {"vocals", "bass", "drums", "metronome"} and again.bpm == 120.0
    # Guardar otra vez el mismo tono no pisa la anterior
    assert s.export_transposed(2)["name"] == "Tono +2 semitonos (2)"
    assert s.export_transposed(-1)["name"] == "Tono -1 semitono"


# ------------------------------------------------------------------------ exportar mezcla
def _tone(path: Path, amp: float, secs: float = 1.0, sr: int = SR, mono: bool = False, fmt: str | None = None) -> Path:
    y = np.full(int(sr * secs), amp, dtype=np.float32)
    sf.write(str(path), y if mono else np.stack([y, y], 1), sr, subtype="FLOAT" if fmt is None else fmt)
    return path


def test_export_mix_respects_volumes_and_selection(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    folder = tmp_path / "song"
    folder.mkdir()
    _tone(folder / "S - Voz.wav", 0.2)
    _tone(folder / "S - Bajo.wav", 0.1, secs=2.0, mono=True)          # mono y más larga
    _tone(folder / "S - Batería.wav", 0.3, sr=48000)                  # otra frecuencia de muestreo
    s = sessions.session_from_folder(folder)
    s.tempo_state = "done"

    r = s.export_mix([("vocals", 0.5), ("bass", 1.5), ("drums", 0.0)])   # volumen 0 = no entra
    out = folder / "S - Mezcla (Voz + Bajo).wav"
    assert r["file"] == out.name and r["tracks"] == ["Voz", "Bajo"] and r["gain_db"] == 0
    y, sr = sf.read(str(out), dtype="float32", always_2d=True)
    assert sr == SR and y.shape == (2 * SR, 2)                        # largo de la pista más larga, estéreo
    assert np.allclose(y[100], 0.5 * 0.2 + 1.5 * 0.1, atol=1e-4)      # mono suma igual en L y R
    assert np.allclose(y[-100], 0.15, atol=1e-4)
    # Otra vez: no se pisa; y al reabrir la carpeta aparece como mezcla (silenciada por defecto)
    assert s.export_mix([("vocals", 0.5), ("bass", 1.5)])["file"] == "S - Mezcla (Voz + Bajo) (2).wav"
    assert {t.key for t in sessions.session_from_folder(folder).tracks} >= {"mezcla", "mezcla-2"}

    # Frecuencias distintas: se remuestrea a la de la primera pista
    r = s.export_mix([("vocals", 1.0), ("drums", 1.0)])
    y, sr = sf.read(str(folder / r["file"]), dtype="float32")
    assert sr == SR and abs(len(y) - SR) < 50 and np.allclose(y[SR // 2], 0.5, atol=1e-3)
    assert not any((tmp_path / "pitch").rglob("mix-*"))               # sin temporales


def test_export_mix_avoids_clipping_and_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    for n in ("Voz", "Bajo", "Guitarra", "Piano", "Otros"):
        _tone(tmp_path / f"S - {n}.wav", 0.4)
    s = sessions.session_from_folder(tmp_path)
    keys = [t.key for t in s.tracks]
    r = s.export_mix([(k, 1.0) for k in keys])
    assert r["file"] == "S - Mezcla (5 pistas).wav" and r["gain_db"] < 0
    y, _ = sf.read(str(tmp_path / r["file"]), dtype="float32")
    assert abs(float(np.abs(y).max()) - sessions.MIX_CEILING) < 1e-3
    with pytest.raises(ValueError):
        s.export_mix([])
    with pytest.raises(ValueError):
        s.export_mix([("no-existe", 1.0)])
    with pytest.raises(ValueError):
        s.export_mix([(keys[0], 3.0)])


def test_export_mix_transposed_keeps_format(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    _clicks(tmp_path / "S - Voz.wav", 100, secs=4)
    _clicks(tmp_path / "S - Batería.wav", 100, secs=4, freq=200)
    (tmp_path / "stemforge.json").write_text(json.dumps({"format": "flac"}))
    s = sessions.session_from_folder(tmp_path)
    r = s.export_mix([("vocals", 1.0), ("drums", 1.0)], semitones=2)
    assert r["file"] == "S - Mezcla (Voz + Batería) (+2).flac"
    assert sf.info(str(tmp_path / r["file"])).format == "FLAC"
    # Solo batería (sin tono): el nombre no lleva el tono
    assert s.export_mix([("drums", 1.0)], semitones=2)["file"] == "S - Mezcla (Batería).flac"


def test_pan_law_matches_web_audio():
    x = np.array([[0.4, 0.2]], dtype=np.float32)
    assert np.allclose(sessions.pan_stereo(x, 0.0), x)
    assert np.allclose(sessions.pan_stereo(x, -1.0), [[0.6, 0.0]], atol=1e-6)      # todo a la izquierda
    assert np.allclose(sessions.pan_stereo(x, 1.0), [[0.0, 0.6]], atol=1e-6)
    g = np.cos(0.5 * np.pi / 2)                                                     # -0.5: x = 0.5
    assert np.allclose(sessions.pan_stereo(x, -0.5), [[0.4 + 0.2 * g, 0.2 * np.sin(0.5 * np.pi / 2)]], atol=1e-6)


def test_export_mix_applies_pan(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    _tone(tmp_path / "S - Voz.wav", 0.2)
    _tone(tmp_path / "S - Bajo.wav", 0.1, mono=True)
    s = sessions.session_from_folder(tmp_path)
    r = s.export_mix([("vocals", 1.0, -1.0), ("bass", 1.0, 1.0)])
    y, _ = sf.read(str(tmp_path / r["file"]), dtype="float32")
    assert np.allclose(y[100], [0.4, 0.2], atol=1e-4)                 # voz a la izq. (L+R), bajo a la der.
    with pytest.raises(ValueError):
        s.export_mix([("vocals", 1.0, 2.0)])
    assert s.to_dict()["beats"] == [] and "beats" in s.tempo()


# ------------------------------------------------------------------------- cuenta previa
def test_count_in_plan():
    beats = [0.3 + 0.5 * i for i in range(20)]
    plan = analysis.count_in(beats, 120.0)
    assert plan["period"] == pytest.approx(0.5) and plan["preroll"] == pytest.approx(3.7)
    assert plan["clicks"] == pytest.approx([0.5 * k for k in range(8)])      # empieza en 0
    assert plan["clicks"][-1] + plan["period"] == pytest.approx(beats[0] + plan["preroll"])   # 9.º = 1.er pulso
    long_intro = analysis.count_in([5.0 + 0.5 * i for i in range(10)], None)
    assert long_intro["preroll"] == 0 and long_intro["clicks"][0] == pytest.approx(1.0)
    assert analysis.count_in([], 100.0)["preroll"] == pytest.approx(4.8)       # solo BPM: desde el inicio
    assert analysis.count_in([], None) is None


def test_export_mix_with_count_in(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    _tone(tmp_path / "S - Voz.wav", 0.2, secs=2.0)
    (tmp_path / "stemforge.json").write_text(json.dumps({"bpm": 120.0, "beats": [0.25 + 0.5 * i for i in range(4)]}))
    s = sessions.session_from_folder(tmp_path)
    plan = s.to_dict()["count_in"]
    assert plan["preroll"] == pytest.approx(3.75)
    voz = next(t.key for t in s.tracks if t.label == "Voz")
    r = s.export_mix([(voz, 1.0)], count_in=(0.5, 1.0))                        # cuenta a la derecha
    assert r["file"] == "S - Mezcla con cuenta (Voz).wav" and r["preroll"] == pytest.approx(3.75)
    y, sr = sf.read(str(tmp_path / r["file"]), dtype="float32")
    pre = int(round(3.75 * sr))
    assert abs(len(y) - (pre + 2 * sr)) <= 1                                  # cuenta + canción completa
    assert np.allclose(y[pre + 100], 0.2, atol=1e-4)                          # la voz entra después de la cuenta
    for k, t in enumerate(plan["clicks"]):                                    # 8 clics, solo en el canal derecho
        i = int(round(t * sr))
        seg = y[i:i + int(0.02 * sr)]
        assert np.abs(seg[:, 1]).max() > 0.2 and np.abs(seg[:, 0]).max() < 1e-6, k
    assert np.abs(y[int(0.3 * sr):int(0.45 * sr)]).max() < 1e-6              # silencio entre clics
    with pytest.raises(ValueError):                                           # sin tempo no hay cuenta
        s.bpm, s.beats = None, []
        s.export_mix([(voz, 1.0)], count_in=(1.0, 0.0))


# --------------------------------------------------- edición en clips (mover, dividir, eliminar)
def test_export_mix_with_moved_clips(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    _tone(tmp_path / "S - Voz.wav", 0.2)
    _tone(tmp_path / "S - Bajo.wav", 0.1)
    s = sessions.session_from_folder(tmp_path)
    key = {t.label: t.key for t in s.tracks}
    r = s.export_mix([(key["Voz"], 1.0, 0.0, [[0.5, 0.0, 1.0]]), (key["Bajo"], 1.0, 0.0, [[-0.25, 0.0, 1.0]])])
    y, sr = sf.read(str(tmp_path / r["file"]), dtype="float32")
    assert len(y) == int(1.5 * sr)                                   # la voz termina en 1,5 s
    assert np.allclose(y[int(0.1 * sr)], 0.1, atol=1e-4)            # solo el bajo (adelantado, cortado)
    assert np.allclose(y[int(0.6 * sr)], 0.3, atol=1e-4)            # ambos
    assert np.allclose(y[int(1.0 * sr)], 0.2, atol=1e-4)            # el bajo ya terminó (0,75 s)
    with pytest.raises(ValueError):
        s.export_mix([(key["Voz"], 1.0, 0.0, [[999.0, 0.0, 1.0]])])
    with pytest.raises(ValueError):
        s.export_mix([(key["Voz"], 1.0, 0.0, [[0.0, 0.8, 0.2]])])    # fin antes del inicio


def test_export_mix_with_split_and_deleted_clips(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    t = np.arange(2 * SR) / SR
    y = (0.1 + 0.1 * (t >= 1.0)).astype(np.float32)                 # 0,1 el primer segundo, 0,2 el segundo
    sf.write(str(tmp_path / "S - Voz.wav"), np.stack([y, y], 1), SR, subtype="FLOAT")
    _tone(tmp_path / "S - Bajo.wav", 0.05, secs=3.0)
    s = sessions.session_from_folder(tmp_path)
    key = {t.label: t.key for t in s.tracks}
    # Voz dividida en 1,0 s: el primer trozo se elimina y el segundo se corre +0,5 s. Bajo: sin clips (eliminado).
    r = s.export_mix([(key["Voz"], 1.0, 0.0, [[0.5, 1.0, 2.0]]), (key["Bajo"], 1.0, 0.0, [])])
    out, sr = sf.read(str(tmp_path / r["file"]), dtype="float32")
    assert len(out) == int(2.5 * sr)
    assert np.abs(out[: int(1.5 * sr) - 1]).max() < 1e-6             # silencio donde estaba el trozo eliminado
    assert np.allclose(out[int(2.0 * sr)], 0.2, atol=1e-4)
    # Dos trozos del mismo archivo: se pueden reordenar
    r = s.export_mix([(key["Voz"], 1.0, 0.0, [[1.0, 0.0, 1.0], [-1.0, 1.0, 2.0]])])
    out, _ = sf.read(str(tmp_path / r["file"]), dtype="float32")
    assert np.allclose(out[int(0.5 * sr)], 0.2, atol=1e-4) and np.allclose(out[int(1.5 * sr)], 0.1, atol=1e-4)
    with pytest.raises(ValueError):                                   # nada que exportar
        s.export_mix([(key["Bajo"], 1.0, 0.0, [])])


def test_clips_are_saved_and_reopened(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "PITCH_DIR", tmp_path / "pitch")
    _clicks(tmp_path / "S - Voz.wav", 100, secs=4)
    _clicks(tmp_path / "S - Batería.wav", 100, secs=4, freq=200)
    (tmp_path / "stemforge.json").write_text(json.dumps({"stems": {}, "bpm": 100.0, "beats": [0.5, 1.1]}))
    s = sessions.session_from_folder(tmp_path)
    voz = [[0.12345, 0.0, 1.5], [0.2, 2.0, 4.0]]
    assert s.set_clips({"vocals": voz, "drums": [[-0.02, 0, 4]]})["vocals"] == [[0.1235, 0.0, 1.5], [0.2, 2.0, 4.0]]
    meta = json.loads((tmp_path / "stemforge.json").read_text())
    assert meta["clips"] == {"S - Voz.wav": [[0.1235, 0.0, 1.5], [0.2, 2.0, 4.0]], "S - Batería.wav": [[-0.02, 0.0, 4.0]]}
    again = {t.key: t.clips for t in sessions.session_from_folder(tmp_path).tracks}
    assert again["vocals"] == [[0.1235, 0.0, 1.5], [0.2, 2.0, 4.0]] and again["metronome"] is None
    assert sessions.session_from_folder(tmp_path).to_dict()["tracks"][0]["clips"] is not None
    for bad in ({"no-existe": None}, {"vocals": [[0, 1, 1]]}, {"vocals": [[0, -1, 1]]}, {"vocals": "x"}):
        with pytest.raises(ValueError):
            s.set_clips(bad)
    # La versión en otro tono conserva la edición
    out = s.export_transposed(1)
    sub = json.loads((Path(out["folder"]) / "stemforge.json").read_text())
    assert sub["clips"] == {"S - Voz (+1).wav": [[0.1235, 0.0, 1.5], [0.2, 2.0, 4.0]], "S - Batería.wav": [[-0.02, 0.0, 4.0]]}
    s.set_clips({"vocals": None, "drums": None})
    assert json.loads((tmp_path / "stemforge.json").read_text())["clips"] == {}
