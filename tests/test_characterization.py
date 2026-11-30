"""Characterization tests: freeze current behavior before the refactor.

These tests describe what the code does TODAY, including bugs. They are the
safety net for the compatibility-first refactor; do not "fix" them here.
"""
from pathlib import Path

import pytest

from app import state
from app.api import jobs
from app.services import clips, storage


# ---------- planner ----------

def test_plan_clips_fixed_drops_the_remainder():
    # 1200s with 180s clips -> 6 clips (1080s), the last 120s are discarded.
    assert clips.plan_clips(1200.0, "Por duración fija", 3, 0.0, 30.0, 180.0) == [
        (0.0, 180.0, 0.0), (180.0, 180.0, 0.0), (360.0, 180.0, 0.0),
        (540.0, 180.0, 0.0), (720.0, 180.0, 0.0), (900.0, 180.0, 0.0),
    ]


def test_plan_clips_equal_parts_spreads_the_remainder():
    plan = clips.plan_clips(1200.0, "Partes iguales", 7, 0.0, 30.0, 180.0)
    assert len(plan) == 7
    assert plan[0][0] == pytest.approx(0.0)
    assert plan[-1][0] == pytest.approx(1200.0 / 7 * 6)
    assert sum(d for _, d, _ in plan) == pytest.approx(1200.0)


def test_plan_clips_personalizado_returns_one_clip_of_custom_dur():
    # This branch is currently dead: jobs.py implements Personalizado inline.
    assert clips.plan_clips(1200.0, "Personalizado", 3, 60.0, 30.0, 180.0) == [
        (60.0, 30.0, 0.0)
    ]


def test_plan_clips_automatico_returns_none():
    assert clips.plan_clips(1200.0, "Automático", 3, 0.0, 30.0, 180.0) is None


def test_plan_clips_video_completo():
    assert clips.plan_clips(1200.0, "Video completo", 3, 0.0, 30.0, 180.0) == [
        (0.0, 1200.0, 0.0)
    ]


# ---------- jobs.generate dispatch ----------

@pytest.fixture
def generate_spy(monkeypatch):
    calls = {}

    monkeypatch.setattr(jobs.tr, "extract_audio", lambda p: Path("fake.wav"))
    monkeypatch.setattr(jobs.tr, "interest_curve", lambda wav, words, dur: ([0.5], 1))
    monkeypatch.setattr(jobs.tr, "load_transcript", lambda *a: [])
    monkeypatch.setattr(jobs.tr, "transcribe_clip", lambda *a: [])
    monkeypatch.setattr(jobs.st, "settings_fp", lambda *a: "fp1234")
    monkeypatch.setattr(jobs.st, "read_manifest", lambda: None)
    monkeypatch.setattr(jobs.st, "save_manifest",
                        lambda *a: calls.__setitem__("saved", True))
    monkeypatch.setattr(jobs.cl, "render",
                        lambda *a, **k: calls.__setitem__("rendered", True))
    monkeypatch.setattr(jobs.vid, "detect_cam_range", lambda *a: None)
    monkeypatch.setattr(jobs.config, "load_cfg", lambda: {})

    def fake_pick(wav, words, dur, clip_len, n, cs):
        calls["pick"] = (clip_len, n)
        return [(0.0, clip_len, 0.5)]

    def fake_plan(dur, mode, n, start, custom_s, clip_len):
        calls["plan"] = (dur, mode, n, start, custom_s, clip_len)
        return [(0.0, clip_len, 0.0)]

    monkeypatch.setattr(jobs.tr, "pick_clips", fake_pick)
    monkeypatch.setattr(jobs.cl, "plan_clips", fake_plan)

    monkeypatch.setitem(state.STATE, "video", "fake.mp4")
    monkeypatch.setitem(state.STATE, "W", 1280)
    monkeypatch.setitem(state.STATE, "H", 720)
    monkeypatch.setitem(state.STATE, "dur", 1200.0)
    monkeypatch.setitem(state.STATE, "results", [])
    return calls


def test_generate_fixed_mode_dispatch(generate_spy):
    jobs.generate("char-fixed", {"mode": "Por duración fija", "clip_len": 180})
    assert generate_spy["plan"] == (1200.0, "Por duración fija", 3, 0.0, 30.0, 180.0)
    assert "pick" not in generate_spy
    assert state.JOBS["char-fixed"]["done"] is True


def test_generate_equal_parts_recomputes_n(generate_spy):
    jobs.generate("char-equal", {"mode": "Partes iguales", "clip_len": 180})
    assert generate_spy["plan"][2] == 7  # ceil(1200/180)
    assert generate_spy["plan"][1] == "Partes iguales"


def test_generate_automatico_uses_default_n_and_no_subtitles(generate_spy):
    jobs.generate("char-auto", {"mode": "Automático", "clip_len": 180})
    assert "plan" not in generate_spy
    assert generate_spy["pick"] == (180, 3)  # frontend never sends n


def test_generate_personalizado_is_inline_and_ignores_planner(generate_spy):
    jobs.generate("char-range", {"mode": "Personalizado", "clip_len": 180,
                                 "start_s": 60, "end_s": 150})
    assert "plan" not in generate_spy
    assert "pick" not in generate_spy
    assert state.JOBS["char-range"]["done"] is True


# ---------- cache fingerprint ----------

def test_settings_fingerprint_is_stable():
    options = {"layout": "overlay", "cam_top": True, "fit": False, "subs": True,
               "share": 45, "cx": 0.0, "cy": 60.0, "cw": 28}
    assert storage.settings_fp(options, "Por duración fija", 2, 3, 0, 30, "tiny", "es") == "6246b498"


# ---------- facecam crop embedded in the ffmpeg command ----------

def _filter_complex(monkeypatch, width, height, options):
    captured = {}

    class FakeProc:
        returncode = 0

        def communicate(self):
            return "", ""

    def fake_popen(cmd, **kwargs):
        captured["cmd"] = cmd
        return FakeProc()

    monkeypatch.setattr(clips.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(clips, "make_ass", lambda *args, **kwargs: None)
    clips.render(Path("source.mp4"), 0.0, 60.0, [], Path("out.mp4"),
                 width, height, options)
    cmd = captured["cmd"]
    return cmd[cmd.index("-filter_complex") + 1]


def test_render_split_crop_characterization(monkeypatch):
    options = {"layout": "split", "cam_top": True, "fit": False, "subs": False,
               "share": 30, "cx": 0.81, "cy": 38.66, "cw": 28}
    fc = _filter_complex(monkeypatch, 1280, 720, options)
    assert "crop=358:358:10:278" in fc   # fw=28% of 1280, fy=38.66% of 720
    assert "scale=384:384" in fc         # cam_h = 30% of the 1280 canvas height
    assert "game_h=896" not in fc        # game band is implicit in the vstack graph


def test_render_overlay_crop_characterization(monkeypatch):
    options = {"layout": "overlay", "cam_top": True, "fit": False, "subs": False,
               "share": 30, "cx": 0.81, "cy": 38.66, "cw": 28}
    fc = _filter_complex(monkeypatch, 1280, 720, options)
    assert "crop=358:358:10:278" in fc
    assert "scale=216:216" in fc
