"""Unified planner: legacy aliases stay intact, new keys add mm:ss flexibility."""
import http.client
import threading
from http.server import ThreadingHTTPServer

import pytest

from app import config, state
from app.api.routes import Handler
from app.services import planning


@pytest.fixture
def server_port(monkeypatch):
    monkeypatch.setattr(config, "WEB", config.ROOT / "web")
    monkeypatch.setitem(state.STATE, "dur", 1200.0)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=2)


def _post(port, path, body):
    import json
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
    response = conn.getresponse()
    result = (response.status, json.loads(response.read()))
    conn.close()
    return result


def test_plan_endpoint_returns_exact_count(server_port):
    status, data = _post(server_port, "/api/plan", {
        "dur": 1200, "strategy": "sequential", "tail": "short_last",
        "clip_len_s": 90, "range_start_s": 0, "range_end_s": 150,
    })
    assert status == 200
    assert data["count"] == 2
    assert data["clips"] == [{"start": 0.0, "duration": 90.0},
                             {"start": 90.0, "duration": 60.0}]


@pytest.mark.parametrize("mode,strategy,tail", [
    ("Por duración fija", "sequential", "drop"),
    ("Partes iguales", "sequential", "uniform"),
    ("Personalizado", "sequential", "short_last"),
    ("Automático", "intelligent", "short_last"),
])
def test_legacy_modes_map_to_the_new_request(mode, strategy, tail):
    req = planning.from_legacy({"mode": mode, "clip_len": 90}, 1200.0)
    assert (req.strategy, req.tail) == (strategy, tail)
    assert req.clip_seconds == 90.0  # main.js already sends seconds


def test_new_keys_take_precedence_over_legacy_mode():
    req = planning.from_legacy({
        "mode": "Automático", "strategy": "sequential", "tail": "short_last",
        "clip_len": 999, "clip_len_s": 90, "range_start_s": 30, "range_end_s": 150,
        "n": 4,
    }, 1200.0)
    assert req.strategy == "sequential"
    assert req.clip_seconds == 90.0
    assert (req.range_start, req.range_end, req.n) == (30.0, 150.0, 4)


def test_legacy_drop_is_unchanged():
    req = planning.from_legacy({"mode": "Por duración fija", "clip_len": 180}, 1200.0)
    result = [(p.start, p.duration) for p in planning.plan(req, 1200.0)]
    assert result == [(0.0, 180.0), (180.0, 180.0), (360.0, 180.0),
                      (540.0, 180.0), (720.0, 180.0), (900.0, 180.0)]


def test_legacy_uniform_is_unchanged():
    req = planning.from_legacy({"mode": "Partes iguales", "clip_len": 180}, 1200.0)
    result = planning.plan(req, 1200.0)
    assert len(result) == 7
    assert result[-1].start + result[-1].duration == pytest.approx(1200.0)


def test_mmss_duration_and_range_1min30():
    """20:00 video, 1:30 clips, range 00:00-02:30 -> 2 clips (1:30 + 1:00)."""
    req = planning.from_legacy({
        "strategy": "sequential", "tail": "short_last", "clip_len_s": 90,
        "range_start_s": 0, "range_end_s": 150,
    }, 1200.0)
    result = [(p.start, p.duration) for p in planning.plan(req, 1200.0)]
    assert result == [(0.0, 90.0), (90.0, 60.0)]


def test_mmss_duration_2min15_on_full_video():
    req = planning.from_legacy({
        "strategy": "sequential", "tail": "short_last", "clip_len_s": 135,
    }, 1200.0)
    result = planning.plan(req, 1200.0)
    assert len(result) == 9  # 8*135=1080, last is 120
    assert result[-1].duration == pytest.approx(120.0)


def test_mmss_duration_3min30_and_five_minutes():
    for seconds, expected_count in ((210.0, 6), (300.0, 4)):
        req = planning.from_legacy({"strategy": "sequential", "tail": "short_last",
                                    "clip_len_s": seconds}, 1200.0)
        assert len(planning.plan(req, 1200.0)) == expected_count


def test_intelligent_uses_the_chosen_clip_count():
    req = planning.from_legacy({
        "mode": "Automático", "strategy": "intelligent", "n": 7, "clip_len_s": 90,
    }, 1200.0)
    result = planning.plan(req, 1200.0)
    assert len(result) == 7
    assert sum(p.duration for p in result) == pytest.approx(1200.0)


def test_invalid_range_falls_back_to_whole_video():
    req = planning.from_legacy({"range_start_s": 200, "range_end_s": 100}, 1200.0)
    assert req.range_end is None
    assert planning.plan(req, 1200.0)[0].start == pytest.approx(0.0)
