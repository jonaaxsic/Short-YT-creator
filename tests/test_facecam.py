"""Facecam crop is shared with the preview; split subtitles use a slim band."""
from pathlib import Path

from app.services import clips


def test_facecam_crop_matches_the_render_numbers():
    options = {"cw": 28, "cx": 0.81, "cy": 38.66, "share": 30, "layout": "split"}
    assert clips.facecam_crop(1280, 720, options) == (10, 278, 358, 358)


def test_facecam_crop_is_clamped_inside_the_source():
    options = {"cw": 90, "cx": 90, "cy": 95, "share": 30, "layout": "overlay"}
    fx, fy, fw, fh = clips.facecam_crop(1280, 720, options)
    assert 0 <= fx <= 1280 - fw
    assert 0 <= fy <= 720 - fh


def _words():
    return [{"start": 1.0, "end": 2.0, "text": "hola"}]


def _dialogue_ok(line):
    fields = line.removeprefix("Dialogue: ").split(",", 9)
    return len(fields) == 10 and not fields[9].startswith(",")


def _all_dialogues_have_ten_fields(text):
    dialogues = [line for line in text.splitlines() if line.startswith("Dialogue: ")]
    return bool(dialogues) and all(_dialogue_ok(line) for line in dialogues)


def test_make_ass_default_style_is_unchanged(tmp_path):
    path = tmp_path / "default.ass"
    clips.make_ass(_words(), 0, 3, 900, path, 720, 1280)
    text = path.read_text(encoding="utf-8")
    assert "Style: Default,Arial,53," in text
    assert "Style: Banda," not in text
    assert "Default,,0,0,0,," in text
    assert _all_dialogues_have_ten_fields(text)


def test_make_ass_band_is_small_and_has_an_opaque_box(tmp_path):
    path = tmp_path / "band.ass"
    clips.make_ass(_words(), 0, 3, 384, path, 720, 1280, band=True)
    text = path.read_text(encoding="utf-8")
    assert "Style: Banda,Arial,33," in text
    assert ",3,1,0,5,40,40,0,1" in text  # BorderStyle=3, opaque box
    assert "Banda,,0,0,0,," in text
    assert _all_dialogues_have_ten_fields(text)


def test_split_render_uses_the_band_and_vertical_render_does_not(monkeypatch, tmp_path):
    captured = {}

    def fake_make_ass(*args, **kwargs):
        captured.update(kwargs)

    class FakeProc:
        returncode = 0

        def communicate(self):
            return "", ""

    monkeypatch.setattr(clips, "make_ass", fake_make_ass)
    monkeypatch.setattr(clips.subprocess, "Popen", lambda *a, **k: FakeProc())
    options = {"layout": "split", "cam_top": True, "fit": False, "subs": True,
               "share": 30, "cx": 0.81, "cy": 38.66, "cw": 28}

    clips.render(Path("source.mp4"), 0, 60, [], tmp_path / "a.mp4", 1280, 720, options)
    assert captured["band"] is True

    clips.render(Path("source.mp4"), 0, 60, [], tmp_path / "b.mp4", 720, 1280, options)
    assert captured["band"] is False
