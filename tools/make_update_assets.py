"""Genera los archivos que usa el actualizador de StemForge para una release.

- dist/stemforge-app-<versión>.zip  paquete stemforge (código + interfaz), para actualizaciones pequeñas
- dist/latest.json                 manifiesto: versión, runtime, y nombre/URL/tamaño/SHA-256 del paquete

Los instaladores (DMG, Setup.exe) se distribuyen SOLO por torrent, no en GitHub: el manifiesto no
los lista («full» queda vacío). Si cambia el RUNTIME, la app ofrece la versión nueva como descarga
manual y abre las notas de la release, donde están los magnets y los .torrent.

Uso:  .venv/bin/python tools/make_update_assets.py [--dist dist] [--base-url URL]
Luego se suben a la release los archivos listados (ver docs/DESARROLLO.md, «Publicar una versión»).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "vicvinue/stemforge"


def read_const(name: str) -> str:
    text = (ROOT / "stemforge" / "__init__.py").read_text(encoding="utf-8")
    m = re.search(rf"^{name}\s*=\s*['\"]?([^'\"\n]+)['\"]?", text, re.M)
    if not m:
        raise SystemExit(f"No se encontró {name} en stemforge/__init__.py")
    return m.group(1).strip()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_app_zip(out: Path) -> None:
    pkg = ROOT / "stemforge"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(pkg.rglob("*")):
            if path.is_dir() or "__pycache__" in path.parts or path.suffix in (".pyc", ".pyo"):
                continue
            if path.name.startswith("."):
                continue
            zf.write(path, Path("stemforge") / path.relative_to(pkg))


def asset(path: Path, base_url: str) -> dict:
    return {"name": path.name, "url": f"{base_url}/{path.name}", "size": path.stat().st_size,
            "sha256": sha256(path)}


def main(argv: list[str] | None = None) -> list[Path]:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", type=Path, default=ROOT / "dist")
    ap.add_argument("--base-url", help="URL donde quedarán los archivos (por defecto, la release en GitHub)")
    args = ap.parse_args(argv)

    version, runtime = read_const("__version__"), int(read_const("RUNTIME"))
    base_url = (args.base_url or f"https://github.com/{REPO}/releases/download/v{version}").rstrip("/")
    dist = args.dist
    dist.mkdir(parents=True, exist_ok=True)

    app_zip = dist / f"stemforge-app-{version}.zip"
    build_app_zip(app_zip)
    files = [app_zip]

    manifest = {
        "version": version,
        "runtime": runtime,
        "notes_url": f"https://github.com/{REPO}/releases/tag/v{version}",
        "app": asset(app_zip, base_url),
        "full": {},                  # instaladores solo por torrent (ver arriba)
    }
    latest = dist / "latest.json"
    latest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    files.append(latest)
    print(f"StemForge {version} (runtime {runtime}): {app_zip.name} {app_zip.stat().st_size / 1024:.0f} KB")
    for f in files:
        print(f"  {f}")
    return files


if __name__ == "__main__":
    main()
