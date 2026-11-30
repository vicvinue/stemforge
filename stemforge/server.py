"""API local (solo 127.0.0.1) + interfaz web de StemForge."""
from __future__ import annotations

import secrets
import uuid
import zipfile
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel

from . import __version__, config, osutil
from .updater import updater
from .engine import Engine, SeparationRequest
from .jobs import JobManager
from .sessions import SessionStore, session_from_folder, session_from_job
from .analysis import MAX_SEMITONES
from .presets import public_modes, public_stems, public_tiers, plan_for, MODES

WEB_DIR = Path(__file__).parent / "web"
TOKEN = secrets.token_urlsafe(24)
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}

config.ensure_dirs()
settings = config.Settings.load()
manager = JobManager(Engine())
sessions = SessionStore()
app = FastAPI(title="StemForge", docs_url=None, redoc_url=None, openapi_url=None)


def guard(request: Request) -> None:
    """Protege la API local frente a otras webs (CSRF / DNS rebinding)."""
    host = (request.headers.get("host") or "").rsplit(":", 1)[0]
    if host not in ALLOWED_HOSTS:
        raise HTTPException(403, "Host no permitido")
    token = request.headers.get("x-stemforge-token") or request.query_params.get("token")
    if not token or not secrets.compare_digest(token, TOKEN):
        raise HTTPException(403, "Token inválido")


def _job_or_404(job_id: str):
    job = manager.get(job_id)
    if not job:
        raise HTTPException(404, "Trabajo no encontrado")
    return job


# ---------------------------------------------------------------------------- UI
@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    host = (request.headers.get("host") or "").rsplit(":", 1)[0]
    if host not in ALLOWED_HOSTS:
        raise HTTPException(403)
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(html.replace("__STEMFORGE_TOKEN__", TOKEN),
                        headers={"Cache-Control": "no-store"})


@app.get("/static/{name}")
def static(name: str):
    path = (WEB_DIR / name).resolve()
    if path.parent != WEB_DIR.resolve() or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------------------- API
class SettingsIn(BaseModel):
    output_dir: str | None = None
    output_format: str | None = None
    mp3_bitrate: str | None = None
    default_mode: str | None = None
    quality: str | None = None
    drumsep: bool | None = None
    check_updates: bool | None = None


@app.get("/api/info", dependencies=[Depends(guard)])
def info():
    return {"modes": public_modes(), "tiers": public_tiers(), "stems": public_stems(), "settings": settings.__dict__, "device": Engine.device_info(),
            "version": __version__,
            "formats": list(config.OUTPUT_FORMATS)}


@app.post("/api/settings", dependencies=[Depends(guard)])
def update_settings(body: SettingsIn):
    data = body.model_dump(exclude_none=True)
    if "output_format" in data and data["output_format"] not in config.OUTPUT_FORMATS:
        raise HTTPException(400, "Formato no válido")
    if "default_mode" in data and data["default_mode"] not in MODES:
        raise HTTPException(400, "Modo no válido")
    if "quality" in data and data["quality"] not in ("balanced", "max"):
        raise HTTPException(400, "Calidad no válida")
    if "output_dir" in data:
        out = Path(data["output_dir"]).expanduser()
        try:
            out.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise HTTPException(400, f"No se puede usar la carpeta: {exc}") from exc
        data["output_dir"] = str(out)
    for k, v in data.items():
        setattr(settings, k, v)
    settings.save()
    return settings.__dict__


# ------------------------------------------------------------------- actualizaciones
@app.get("/api/update", dependencies=[Depends(guard)])
def update_status():
    return updater.snapshot()


@app.post("/api/update/check", dependencies=[Depends(guard)])
def update_check(force: bool = False):
    """force=False usa la consulta reciente (≤ 6 h); el botón «Buscar actualizaciones» fuerza."""
    return updater.check(force=force)


@app.post("/api/update/download", dependencies=[Depends(guard)])
def update_download():
    return updater.start_download()


@app.post("/api/update/apply", dependencies=[Depends(guard)])
def update_apply():
    if any(j.status in ("queued", "running") for j in manager.list()):
        raise HTTPException(409, "Hay separaciones en curso: espera a que terminen o cancélalas.")
    return updater.apply()


@app.post("/api/choose-folder", dependencies=[Depends(guard)])
def choose_folder():
    """Abre el selector nativo de carpetas (macOS, Windows o Linux)."""
    path = osutil.choose_folder("Carpeta de salida de StemForge", settings.output_dir)
    if not path:
        return {"path": None}
    update_settings(SettingsIn(output_dir=path))
    return {"path": settings.output_dir}


@app.post("/api/jobs", dependencies=[Depends(guard)])
async def create_jobs(
    files: list[UploadFile] = File(...),
    mode: str = Form("stems4"),
    drumsep: bool = Form(False),
    stems: str = Form(""),          # "" o "all" = todos; si no, claves separadas por coma
    mix_selection: bool = Form(False),
    quality: str = Form("balanced"),
    output_format: str = Form("wav"),
):
    if mode not in MODES:
        raise HTTPException(400, "Modo no válido")
    if output_format not in config.OUTPUT_FORMATS:
        raise HTTPException(400, "Formato no válido")
    selected = [s for s in stems.split(",") if s.strip()] if stems.strip().lower() not in ("", "all") else None
    try:
        _, _, chosen = plan_for(mode, drumsep, selected)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    selected = chosen if selected else None
    created = []
    for upload in files:
        name = Path(upload.filename or "audio").name
        if Path(name).suffix.lower() not in config.AUDIO_EXTENSIONS:
            continue
        updir = config.WORK_DIR / "uploads" / uuid.uuid4().hex
        updir.mkdir(parents=True, exist_ok=True)
        dst = updir / name
        with dst.open("wb") as fh:
            while chunk := await upload.read(1 << 20):
                fh.write(chunk)
        req = SeparationRequest(input_path=dst, mode=mode, drumsep=drumsep, stems=selected,
                                mix_selection=bool(mix_selection and selected), quality=quality,
                                output_dir=Path(settings.output_dir), output_format=output_format,
                                mp3_bitrate=settings.mp3_bitrate)
        created.append(manager.submit(req, name, upload_dir=updir).to_dict())
    if not created:
        raise HTTPException(400, "Ningún archivo de audio compatible")
    return created


@app.get("/api/jobs", dependencies=[Depends(guard)])
def list_jobs():
    return [j.to_dict() for j in manager.list()]


@app.post("/api/jobs/{job_id}/cancel", dependencies=[Depends(guard)])
def cancel_job(job_id: str):
    _job_or_404(job_id)
    return {"ok": manager.cancel(job_id)}


@app.delete("/api/jobs/{job_id}", dependencies=[Depends(guard)])
def delete_job(job_id: str):
    _job_or_404(job_id)
    return {"ok": manager.remove(job_id)}


def _stem_path(job_id: str, key: str) -> Path:
    job = _job_or_404(job_id)
    for s in job.stems:
        if s["key"] == key:
            p = Path(s["path"])
            if p.is_file():
                return p
    raise HTTPException(404, "Stem no encontrado")


@app.get("/api/jobs/{job_id}/stems/{key}", dependencies=[Depends(guard)])
def get_stem(job_id: str, key: str):
    p = _stem_path(job_id, key)
    return FileResponse(p, filename=p.name)


@app.get("/api/jobs/{job_id}/zip", dependencies=[Depends(guard)])
def zip_job(job_id: str):
    job = _job_or_404(job_id)
    if job.status != "done":
        raise HTTPException(400, "El trabajo no ha terminado")
    zips = config.WORK_DIR / "zips"
    zips.mkdir(parents=True, exist_ok=True)
    tmp = zips / f"{job.id}-{uuid.uuid4().hex[:6]}.zip"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as zf:
        for s in job.stems:
            p = Path(s["path"])
            if p.is_file():
                zf.write(p, arcname=p.name)
    name = Path(job.output_folder or "stems").name + ".zip"
    return FileResponse(tmp, media_type="application/zip", filename=name,
                        background=BackgroundTask(tmp.unlink, missing_ok=True))


@app.post("/api/jobs/{job_id}/reveal", dependencies=[Depends(guard)])
def reveal(job_id: str):
    job = _job_or_404(job_id)
    if not job.output_folder or not Path(job.output_folder).exists():
        raise HTTPException(404, "Carpeta no encontrada")
    return {"ok": osutil.open_folder(job.output_folder)}


# ------------------------------------------------------------------ mezclador (sesiones)
def _session_or_404(session_id: str):
    session = sessions.get(session_id)
    if not session:
        raise HTTPException(404, "La sesión ya no está abierta")
    return session


@app.post("/api/jobs/{job_id}/session", dependencies=[Depends(guard)])
def open_job_session(job_id: str):
    """Abre en el mezclador las pistas de un trabajo terminado."""
    job = _job_or_404(job_id)
    if job.status != "done":
        raise HTTPException(400, "El trabajo no ha terminado")
    try:
        return sessions.add(session_from_job(job)).to_dict()
    except (OSError, ValueError) as exc:
        raise HTTPException(404, str(exc)) from exc


class FolderIn(BaseModel):
    path: str | None = None   # None = mostrar el selector de carpetas


@app.post("/api/sessions/open-folder", dependencies=[Depends(guard)])
def open_folder_session(body: FolderIn):
    """Abre en el mezclador una carpeta con pistas ya extraídas (una carpeta a la vez)."""
    path = body.path or osutil.choose_folder("Carpeta con las pistas a mezclar", settings.output_dir)
    if not path:
        return {"cancelled": True}
    try:
        return sessions.add(session_from_folder(Path(path))).to_dict()
    except (OSError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/sessions/{session_id}/tempo", dependencies=[Depends(guard)])
def session_tempo(session_id: str):
    return _session_or_404(session_id).tempo()


@app.get("/api/sessions/{session_id}/tracks/{key}", dependencies=[Depends(guard)])
def session_track(session_id: str, key: str, semitones: int = 0, download: bool = False):
    if not -MAX_SEMITONES <= semitones <= MAX_SEMITONES:
        raise HTTPException(400, f"La transposición va de -{MAX_SEMITONES} a +{MAX_SEMITONES} semitonos")
    session = _session_or_404(session_id)
    if download:                                   # el archivo original, para guardarlo
        track = session.track(key)
        if track is None or not track.path.is_file():
            raise HTTPException(404, "Pista no encontrada")
        return FileResponse(track.path, filename=track.path.name)
    try:
        path = session.audio_file(key, semitones)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Pista no encontrada") from exc
    except RuntimeError as exc:
        raise HTTPException(500, str(exc)) from exc
    return FileResponse(path, headers={"Cache-Control": "no-store"})


class ExportIn(BaseModel):
    semitones: int


@app.post("/api/sessions/{session_id}/export", dependencies=[Depends(guard)])
def export_session(session_id: str, body: ExportIn):
    """Guarda las pistas transpuestas en una subcarpeta del proyecto («Tono +2 semitonos»)."""
    session = _session_or_404(session_id)
    try:
        return session.export_transposed(body.semitones, settings.mp3_bitrate)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except (OSError, RuntimeError) as exc:
        raise HTTPException(500, f"No se pudo guardar: {exc}") from exc


class MixPart(BaseModel):
    key: str
    volume: float
    pan: float = 0.0          # -1 (izquierda) … +1 (derecha)
    clips: list[list[float]] | None = None   # [[desplazamiento, inicio, fin], …]; None = el archivo entero


class CountIn(BaseModel):
    volume: float = 0.8
    pan: float = 0.0


class MixIn(BaseModel):
    tracks: list[MixPart]
    semitones: int = 0
    count_in: CountIn | None = None   # el archivo empieza con 2 compases de cuenta previa


@app.post("/api/sessions/{session_id}/mix", dependencies=[Depends(guard)])
def export_mix(session_id: str, body: MixIn):
    """Guarda la mezcla tal como suena (volúmenes, paneo, silencio, solo y tono) en la carpeta del proyecto."""
    session = _session_or_404(session_id)
    try:
        count = (body.count_in.volume, body.count_in.pan) if body.count_in else None
        return session.export_mix([(p.key, p.volume, p.pan, p.clips) for p in body.tracks], body.semitones,
                                  settings.mp3_bitrate, count)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, "Una de las pistas ya no está en la carpeta") from exc
    except (OSError, RuntimeError) as exc:
        raise HTTPException(500, f"No se pudo exportar la mezcla: {exc}") from exc


class LayoutIn(BaseModel):
    clips: dict[str, list[list[float]] | None]


@app.post("/api/sessions/{session_id}/layout", dependencies=[Depends(guard)])
def session_layout(session_id: str, body: LayoutIn):
    """Guarda la edición de las pistas (clips: movidos, divididos o eliminados) en la sesión y en stemforge.json."""
    try:
        return {"clips": _session_or_404(session_id).set_clips(body.clips)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/sessions/{session_id}/reveal", dependencies=[Depends(guard)])
def reveal_session(session_id: str, sub: str | None = None, file: str | None = None):
    """Abre la carpeta de la sesión (o una subcarpeta suya, p. ej. la versión transpuesta).

    Con `file` muestra ese archivo de la carpeta seleccionado (p. ej. la mezcla exportada).
    """
    session = _session_or_404(session_id)
    if file:
        target = (session.folder / file).resolve()
        if target.parent != session.folder.resolve() or not target.is_file():
            raise HTTPException(404, "Archivo no encontrado")
        return {"ok": osutil.reveal_file(target)}
    folder = session.folder
    if sub:
        folder = (session.folder / sub).resolve()
        if folder.parent != session.folder.resolve():
            raise HTTPException(400, "Carpeta no válida")
    if not folder.exists():
        raise HTTPException(404, "Carpeta no encontrada")
    return {"ok": osutil.open_folder(folder)}


@app.post("/api/open-output", dependencies=[Depends(guard)])
def open_output():
    out = Path(settings.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    return {"ok": osutil.open_folder(out)}
