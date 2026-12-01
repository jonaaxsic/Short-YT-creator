"""Facecam crop is shared with the preview; split subtitles use a slim band."""
import http.client
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from app import config, state
from app.api.routes import Handler
from app.services import clips, video


def test_facecam_crop_matches_the_render_numbers():
    options = {"cw": 28, "cx": 0.81, "cy": 38.66, "share": 30, "layout": "split"}
    assert clips.facecam_crop(1280, 720, options) == (10, 278, 238, 238)


def test_split_crop_fills_the_band_without_blur():
    options = {"cw": 28, "cx": 0.81, "cy": 38.66, "share": 30, "layout": "split"}
    _, _, fw, fh = clips.facecam_crop(1280, 720, options, aspect=720 / 384)
    assert fw > fh  # ancho/alto = 1.875, igual que la banda
    assert fh == 126


def test_size_slider_changes_the_crop():
    options = {"cw": 28, "cx": 0.81, "cy": 38.66, "share": 30, "layout": "split"}
    small = clips.facecam_crop(1280, 720, options)
    options["share"] = 70
    large = clips.facecam_crop(1280, 720, options)
    assert large[2] > small[2]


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


def test_only_one_facecam_box_exists():
    root = config.ROOT
    assert "cam-rect" not in (root / "web/index.html").read_text(encoding="utf-8")
    assert "cam-rect" not in (root / "web/css/app.css").read_text(encoding="utf-8")
    assert "cam-rect" not in (root / "web/js/components/facecam.js").read_text(encoding="utf-8")


@pytest.fixture
def server_port(monkeypatch):
    monkeypatch.setitem(state.STATE, "video", "fake.mp4")
    monkeypatch.setitem(state.STATE, "W", 1280)
    monkeypatch.setitem(state.STATE, "H", 720)
    monkeypatch.setitem(state.STATE, "dur", 1200.0)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=2)


def test_streamer_face_is_the_stable_one():
    samples = []
    for n in range(10):
        game_x = 400 + n * 60  # la cara del juego se mueve
        samples.append([(game_x, 120, 90, 90), (100, 200, 80, 80)])
    box = video._streamer_box(samples, 1280, 720)
    assert box is not None
    assert box[0] == pytest.approx(100)
    assert box[1] == pytest.approx(200)


def test_no_stable_face_returns_none():
    samples = [[(n * 90, 100 + n * 40, 80, 80)] for n in range(10)]
    assert video._streamer_box(samples, 1280, 720) is None


def test_box_to_settings_is_close_but_not_cropped():
    cx, cy, cw = video._box_to_settings((100.0, 200.0, 80.0, 80.0), 1280, 720)
    assert cw == pytest.approx(240 / 1280 * 100)
    assert cx == pytest.approx((100 + 40 - 120) / 1280 * 100)
    assert cy == pytest.approx((200 + 40 - 120) / 720 * 100)


def test_track_facecam_recomputes_from_the_stable_face(monkeypatch):
    class FakeCascade:
        def empty(self):
            return False

        def detectMultiScale(self, gray, *args, **kwargs):
            return [(100, 200, 80, 80), (600, 100, 120, 120)]

    monkeypatch.setattr(video.cv2, "CascadeClassifier", lambda *a, **k: FakeCascade())
    monkeypatch.setattr(video, "frame_at", lambda p, t: True)
    monkeypatch.setattr(video.cv2, "cvtColor", lambda frame, code: frame)
    box = video.track_facecam("fake.mp4", 1280, 720, 0.0, 60.0)
    assert box is not None
    assert box[0] == pytest.approx((100 + 40 - 120) / 1280 * 100)


def test_detect_facecam_endpoint_returns_single_box(server_port, monkeypatch):
    monkeypatch.setattr(video, "propose_facecam",
                        lambda *args: (12.5, 30.0, 26.0))
    conn = http.client.HTTPConnection("127.0.0.1", server_port, timeout=5)
    conn.request("POST", "/api/detect-facecam")
    response = conn.getresponse()
    import json
    data = json.loads(response.read())
    conn.close()
    assert response.status == 200
    assert data == {"found": True, "cx": 12.5, "cy": 30.0, "cw": 26.0}


def test_detect_facecam_endpoint_without_detection(server_port, monkeypatch):
    monkeypatch.setattr(video, "propose_facecam", lambda *args: None)
    conn = http.client.HTTPConnection("127.0.0.1", server_port, timeout=5)
    conn.request("POST", "/api/detect-facecam")
    response = conn.getresponse()
    import json
    data = json.loads(response.read())
    conn.close()
    assert data == {"found": False}
