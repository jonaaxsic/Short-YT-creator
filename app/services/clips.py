"""Planificación, subtítulos y render de clips."""
import subprocess
from pathlib import Path

import cv2
import numpy as np

from .. import config as cfg


def plan_clips(dur, mode, n, start=0.0, custom_dur=30.0, clip_len=60):
    """Manual clip plans; returns None for automatic selection."""
    if mode == "Por duración fija":
        step = float(clip_len)
        count = max(int(dur // step), 1)
        return [(i * step, min(step, dur - i * step), 0.0) for i in range(count)]
    if mode == "Video completo":
        return [(0.0, float(dur), 0.0)]
    if mode == "Partes iguales":
        step = dur / int(n)
        return [(i * step, step, 0.0) for i in range(int(n))]
    if mode == "Personalizado":
        s = min(max(float(start), 0.0), max(dur - 1.0, 0.0))
        d = min(max(float(custom_dur), 1.0), dur - s)
        return [(s, d, 0.0)]
    return None

# ---------- subtítulos ----------
def ts(t):
    t = max(t, 0); h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def make_ass(words, start, dur, y, path, width=1080, height=1920, band=False):
    """Subtítulos animados. `band` usa una caja delgada centrada en la unión."""
    ws = [dict(w, start=w["start"] - start, end=w["end"] - start)
          for w in words if w["start"] >= start and w["end"] <= start + dur]
    styles = [f"Style: Default,Arial,{int(80 * height / 1920)},&H00FFFFFF,&H000000FF,"
              "&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,2,5,40,40,0,1"]
    style = "Default"
    if band:
        # BorderStyle=3 + BackColour semitransparente -> franja pequeña y legible
        # que no tapa ni la facecam ni el juego en pantalla dividida.
        styles.append(f"Style: Banda,Arial,{int(50 * height / 1920)},&H00FFFFFF,&H000000FF,"
                      "&H00000000,&H90000000,-1,0,0,0,100,100,0,0,3,1,0,5,40,40,0,1")
        style = "Banda"
    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {width}\nPlayResY: {height}\n\n[V4+ Styles]\n"
            "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,"
            "Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
            + "\n".join(styles) + "\n\n"
            "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    lines = []
    for g in range(0, len(ws), 3):
        grp = ws[g:g + 3]
        for i, w in enumerate(grp):
            end = grp[i + 1]["start"] if i + 1 < len(grp) else w["end"]
            txt = " ".join(("{\\c&H00FFFF&}%s{\\c&HFFFFFF&}" if j == i else "%s") % x["text"].upper()
                           for j, x in enumerate(grp))
            lines.append(f"Dialogue: 0,{ts(w['start'])},{ts(end)},{style},,0,0,0,,"
                         f"{{\\pos({width // 2},{y})}}{txt}")
    Path(path).write_text(head + "\n".join(lines), encoding="utf-8")

# ---------- render ----------
def circle_mask(size):
    """Precomputed circular alpha mask: much faster than a per-pixel geq expression."""
    p = cfg.WORK / f"_mask_{size}.png"
    if not p.exists():
        img = np.zeros((size, size), np.uint8)
        cv2.circle(img, (size // 2, size // 2), size // 2, 255, -1, lineType=cv2.LINE_AA)
        cv2.imwrite(str(p), img)
    return p


def canvas_size(W, H):
    """Lienzo 9:16: al menos 720p y nunca por encima de 1080p."""
    ow = max(2, min(1080, H if W > H else W) // 2 * 2)
    return ow, int(ow * 16 / 9) // 2 * 2


def facecam_crop(W, H, o):
    """Recorte de la facecam en píxeles de la fuente (única fuente de verdad).

    "Tamaño" modula "Ancho" para que la barra tenga efecto visible tanto en el
    preview como en el render; 45 % es el punto neutro.
    """
    width = float(o["cw"]) * float(o.get("share", 45)) / 45
    fw = min(int(W * width / 100) // 2 * 2, max(2, min(W, H) // 2 * 2))
    fh = fw
    fx = min(max(int(W * o["cx"] / 100), 0), W - fw)
    fy = min(max(int(H * o["cy"] / 100), 0), H - fh)
    return fx, fy, fw, fh


def render(video, start, dur, words, out, W, H, o, on_process=None):
    ass = f"{out.stem}.ass"
    ow, oh = canvas_size(W, H)
    extra_inputs = []
    if W > H and o.get("layout") == "overlay":  # facecam cuadrada flotante
        size = min(max(int(ow * o["share"] / 100) // 2 * 2, 200), ow // 2)
        fx, fy, fw, fh = facecam_crop(W, H, o)
        cam = f"crop={fw}:{fh}:{fx}:{fy},scale={size}:{size}[cam]"
        fc = ("[0:v]split=2[g][c];"
              f"[g]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh}[game];"
              f"[c]{cam};"
              f"[game][cam]overlay={int(ow * 40 / 1080)}:{int(oh * 180 / 1920)}[s]")
        seam = int(oh * 1400 / 1920) // 2 * 2
    elif W > H:  # horizontal -> pantalla dividida con facecam cuadrada
        cam_h = int(oh * o["share"] / 100) // 2 * 2; game_h = oh - cam_h
        fx, fy, fw, fh = facecam_crop(W, H, o)
        cam = (f"[a]split[c1][c2];"
               f"[c1]crop={fw}:{fh}:{fx}:{fy},scale={cam_h}:{cam_h}[camsq];"
               f"[c2]crop={fw}:{fh}:{fx}:{fy},"
               f"scale={ow}:{cam_h}:force_original_aspect_ratio=increase,"
               f"crop={ow}:{cam_h},boxblur=20:5[cambg];"
               f"[cambg][camsq]overlay=(W-w)/2:0[cam]")
        if o["fit"]:
            game = (f"[b]split[b1][b2];[b1]scale={ow}:{game_h}:force_original_aspect_ratio=increase,"
                    f"crop={ow}:{game_h},boxblur=25:5[bg];[b2]scale={ow}:-2[fg];[bg][fg]overlay=0:(H-h)/2[game];")
            split = "split=2[a][b]"
        else:
            asp = ow / game_h
            gw, gh = (int(H * asp), H) if W / H > asp else (W, int(W / asp))
            gw, gh = gw // 2 * 2, gh // 2 * 2
            game = f"[b]crop={gw}:{gh}:{(W-gw)//2}:{(H-gh)//2},scale={ow}:{game_h}[game];"
            split = "split=2[a][b]"
        order = "[cam][game]" if o["cam_top"] else "[game][cam]"
        seam = cam_h if o["cam_top"] else game_h
        fc = f"[0:v]{split};{cam};{game}{order}vstack=inputs=2[s]"
    else:      # ya es vertical
        seam = int(oh * 1400 / 1920) // 2 * 2
        fc = f"[0:v]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh}[s]"
    if o["subs"]:
        band = W > H and o.get("layout") == "split"
        make_ass(words, start, dur, seam, cfg.WORK / ass, ow, oh, band=band)
        fc += f";[s]ass={ass}[v]"
    else:
        fc += ";[s]null[v]"
    cmd = [cfg.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", str(start), "-t", str(dur), "-i", str(video), *extra_inputs, "-filter_complex", fc,
           "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, cwd=cfg.WORK, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, text=True)
    if on_process is not None:
        on_process(proc)
    _, err = proc.communicate()
    if proc.returncode:
        raise RuntimeError(err[-1500:])
