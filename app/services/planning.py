"""Planificación unificada de clips con adaptador del contrato legacy.

`jobs.generate` sigue aceptando el dict de siempre. Este módulo traduce ese
dict a una petición tipada y produce el plan, sin cambiar ningún endpoint.
"""
import math
from dataclasses import dataclass
from typing import Literal

from . import clips as clip_service


@dataclass(frozen=True)
class ClipPlan:
    start: float
    duration: float
    score: float = 0.0


@dataclass(frozen=True)
class GenerateRequest:
    strategy: Literal["sequential", "intelligent"] = "sequential"
    clip_seconds: float = 120.0
    tail: Literal["short_last", "uniform", "drop"] = "short_last"
    range_start: float = 0.0
    range_end: float | None = None
    n: int | None = None


_LEGACY_MODES = {
    "Por duración fija": ("sequential", "drop"),
    "Partes iguales": ("sequential", "uniform"),
    "Personalizado": ("sequential", "short_last"),
    "Automático": ("intelligent", "short_last"),
}


def from_legacy(settings, duration):
    """Traduce el dict histórico a GenerateRequest, priorizando las claves nuevas."""
    mode = settings.get("mode") or "Por duración fija"
    strategy, tail = _LEGACY_MODES.get(mode, ("sequential", "drop"))
    if settings.get("strategy") in ("sequential", "intelligent"):
        strategy = settings["strategy"]
    if settings.get("tail") in ("short_last", "uniform", "drop"):
        tail = settings["tail"]

    # Históricamente main.js enviaba clip_len ya en segundos (minutos * 60).
    clip_seconds = float(settings.get("clip_len_s", settings.get("clip_len", 120)) or 120)
    if clip_seconds <= 0:
        clip_seconds = 120.0

    start = float(settings.get("range_start_s", settings.get("start_s", 0)) or 0)
    end = settings.get("range_end_s", settings.get("end_s"))
    end = float(end) if end not in (None, "") else None
    start = max(0.0, start)
    if end is not None and end <= start:
        start, end = 0.0, None  # rango inválido -> video completo

    n = settings.get("n")
    n = max(1, int(n)) if n not in (None, "") else None
    return GenerateRequest(strategy, clip_seconds, tail, start, end, n)


def plan(request, duration):
    """Devuelve los clips exactos. Las colas legacy delegan en plan_clips."""
    start = request.range_start
    end = request.range_end if request.range_end is not None else float(duration)
    if end <= start:
        end = float(duration)
    span = max(0.0, end - start)
    step = request.clip_seconds

    if request.strategy == "intelligent":
        count = request.n or max(1, math.ceil(span / step))
        duration = span / count
        return [ClipPlan(start + i * duration, duration) for i in range(count)]

    if request.tail == "drop":
        legacy = clip_service.plan_clips(span, "Por duración fija",
                                         request.n or 3, 0.0, 30.0, step)
        return [ClipPlan(start + s0, d, score) for s0, d, score in legacy]
    if request.tail == "uniform":
        count = max(1, math.ceil(span / step))
        legacy = clip_service.plan_clips(span, "Partes iguales", count, 0.0, 30.0, step)
        return [ClipPlan(start + s0, d, score) for s0, d, score in legacy]

    count = max(1, math.ceil(span / step))
    return [ClipPlan(start + i * step, min(step, span - i * step)) for i in range(count)]
