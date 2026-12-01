"""Ejecución en segundo plano y progreso de generación."""
import time
from pathlib import Path

from .. import config, state
from ..services import clips as cl
from ..services import planning
from ..services import storage as st
from ..services import transcription as tr
from ..services import video as vid


def job_update(job_id, progress, message):
    state.JOBS[job_id] = {"progress": progress, "message": message, "done": False}


def generate(job_id, s):
    try:
        p = Path(state.STATE["video"])
        W, H, dur = state.STATE["W"], state.STATE["H"], state.STATE["dur"]
        req = planning.from_legacy(s, dur)
        model, lang, gpu = s.get("model", "tiny"), s.get("lang", "es"), s.get("gpu", False)
        job_update(job_id, 0.02, "Extrayendo audio...")
        wav = tr.extract_audio(p)
        # Transcripción por clip también en Inteligente: transcribir el video
        # completo bloquea la barra en "Extrayendo audio" durante minutos.
        use_fast = True
        if use_fast:
            curve, cs = tr.interest_curve(wav, [], dur)
        else:
            words = tr.load_transcript(p, wav, model, lang, gpu)
            curve, cs = tr.interest_curve(wav, words, dur)
        state.STATE["curve"] = curve
        job_update(job_id, 0.10, "Buscando los mejores momentos...")
        clip_len = int(req.clip_seconds)
        n = req.n or 3
        if req.strategy == "intelligent":
            if req.range_start > 0 or req.range_end is not None:
                lo = int(req.range_start)
                hi = int(req.range_end if req.range_end is not None else dur)
                local = tr.pick_clips(wav, [], max(1, hi - lo), clip_len, n, cs[lo:hi])
                clips = [(lo + s0, d0, score) for s0, d0, score in local]
            else:
                clips = tr.pick_clips(wav, [], dur, clip_len, n, cs)
        else:
            clips = [(item.start, item.duration, item.score)
                     for item in planning.plan(req, dur)]
        total = max(len(clips), 1)
        o = {"layout": s.get("layout", "overlay"), "cam_top": bool(s.get("cam_top", True)),
             "fit": bool(s.get("fit", False)), "subs": bool(s.get("subs", True)) and not s.get("expres"),
             "share": int(s.get("share", 45)), "cx": float(s.get("cx", 0)),
             "cy": float(s.get("cy", 60)), "cw": int(s.get("cw", 28))}
        fp = st.settings_fp_v2(o, req, model, lang, s.get("translate", False),
                               s.get("track_face", False), str(p))
        old = st.read_manifest()
        same = bool(old and old[0].get("fp") == fp)
        results = []
        t0 = time.perf_counter()
        for i, (s0, d0, score) in enumerate(clips, 1):
            if job_id in state.CANCELLED:
                state.CANCELLED.discard(job_id)
                state.PROCESSES.pop(job_id, None)
                state.JOBS[job_id] = {"done": True, "cancelled": True,
                                      "progress": 0, "message": "Generación cancelada"}
                return
            job_update(job_id, 0.10 + 0.85 * (i - 1) / total, f"Clip {i} de {total}...")
            out = config.OUT / f"{p.stem}_clip{i}.mp4"
            if same and out.exists() and out.stat().st_size > 1024:
                pass
            else:
                if use_fast and o["subs"]:
                    job_update(job_id, 0.10 + 0.85 * (i - 1) / total,
                               f"Transcribiendo clip {i} de {total}...")
                words_i = (tr.transcribe_clip(p, s0, d0, model, lang, gpu)
                           if use_fast and o["subs"] else [])
                if words_i and s.get("translate"):
                    words_i = tr.translate_words(words_i)
                clip_o = o
                if W > H and s.get("track_face", False):
                    detected = vid.track_facecam(p, W, H, s0, d0)
                    if detected:
                        clip_o = dict(o, cx=detected[0], cy=detected[1], cw=detected[2])
                try:
                    cl.render(p, s0, d0, words_i, out, W, H, clip_o,
                              on_process=lambda proc: state.PROCESSES.__setitem__(job_id, proc))
                except Exception:
                    state.PROCESSES.pop(job_id, None)
                    if job_id in state.CANCELLED:
                        state.CANCELLED.discard(job_id)
                        out.unlink(missing_ok=True)
                        state.JOBS[job_id] = {"done": True, "cancelled": True,
                                              "progress": 0, "message": "Generación cancelada"}
                        return
                    raise
            results.append((out, s0, score))
            elapsed = time.perf_counter() - t0
            job_update(job_id, 0.10 + 0.85 * i / total,
                       f"Clip {i}/{total} · {elapsed:.0f}s")
        st.save_manifest(p, W, H, dur, o, results, fp, state.STATE["quality"])
        state.STATE["results"] = results
        cfg = config.load_cfg()
        if cfg.get("cleanup_source"):
            try: p.unlink(missing_ok=True)
            except Exception: pass
        job_update(job_id, 1.0, f"Listo: {total} clips")
        state.PROCESSES.pop(job_id, None)
        state.JOBS[job_id]["done"] = True
    except Exception as exc:
        state.JOBS[job_id] = {"done": True, "error": str(exc), "progress": 1, "message": "Error"}
