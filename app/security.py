"""Validación de entrada y rutas seguras.

Todas las funciones son aditivas: no cambian el contrato de los endpoints,
solo rechazan entradas que antes podían salirse de su carpeta.
"""
import os
import uuid
from pathlib import Path

ALLOWED_VIDEO_EXT = {".mp4", ".mkv", ".webm", ".mov", ".avi"}
SETTINGS_KEYS = {"theme", "out_dir", "work_dir", "cleanup_source"}
THEMES = {"system", "dark", "light"}
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_MB", "4096")) * 1048576


class UnsafePath(ValueError):
    """Nombre de archivo o ruta fuera de la carpeta permitida."""


def safe_join(base, name):
    """Devuelve base/name garantizando que el resultado no se sale de base."""
    name = str(name)
    if (not name or name in (".", "..") or "/" in name or "\\" in name
            or Path(name).is_absolute()):
        raise UnsafePath(name)
    base = Path(base).resolve()
    candidate = (base / name).resolve()
    if not candidate.is_relative_to(base):
        raise UnsafePath(name)
    return candidate


def safe_upload_name(filename):
    """Genera un nombre propio; el original queda solo como metadato."""
    ext = Path(str(filename)).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXT:
        raise UnsafePath(f"Extensión no permitida: {ext or '(ninguna)'}")
    return f"{uuid.uuid4().hex}{ext}"


def validate_settings(body):
    """Acepta solo claves conocidas y las normaliza; el resto se rechaza."""
    if not isinstance(body, dict):
        raise ValueError("Los ajustes deben ser un objeto JSON")
    unknown = sorted(set(body) - SETTINGS_KEYS)
    if unknown:
        raise ValueError(f"Ajustes desconocidos: {', '.join(unknown)}")
    clean = dict(body)
    if "theme" in clean and clean["theme"] not in THEMES:
        raise ValueError("Tema no válido")
    if "cleanup_source" in clean:
        clean["cleanup_source"] = bool(clean["cleanup_source"])
    for key in ("out_dir", "work_dir"):
        if key in clean:
            clean[key] = str(clean[key])
    return clean


def allowed_hosts():
    extra = os.environ.get("ALLOWED_HOSTS", "")
    return {"127.0.0.1", "localhost"} | {h.strip() for h in extra.split(",") if h.strip()}


def host_ok(host_header):
    host = str(host_header or "").split(":")[0].strip().lower()
    return host in allowed_hosts()


def origin_ok(origin):
    if not origin:
        return True  # clientes sin Origin (curl, mismo equipo)
    host = str(origin).split("://")[-1].split(":")[0].strip().lower()
    return host in allowed_hosts()


def local_path_allowed():
    """"kind=path" solo en modo local; en Docker se desactiva con ALLOW_LOCAL_PATH=0."""
    return (os.environ.get("ALLOW_LOCAL_PATH", "1") != "0"
            and os.environ.get("HOST", "127.0.0.1") != "0.0.0.0")
