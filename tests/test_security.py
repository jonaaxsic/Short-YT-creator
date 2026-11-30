"""Security and protocol tests for the additive hardening slice."""
import http.client
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from app import config, security, state
from app.api.routes import Handler


def test_safe_join_rejects_traversal_and_absolute_paths(tmp_path):
    secret = tmp_path.parent / "secret.mp4"
    secret.write_bytes(b"x")
    assert security.safe_join(tmp_path, "clip.mp4") == tmp_path / "clip.mp4"
    for name in ("../secret.mp4", str(secret), "sub/clip.mp4", "..\\secret.mp4"):
        with pytest.raises(security.UnsafePath):
            security.safe_join(tmp_path, name)


def test_safe_upload_name_keeps_only_allowed_extensions():
    assert security.safe_upload_name("C:\\Videos\\juego.MKV").endswith(".mkv")
    with pytest.raises(security.UnsafePath):
        security.safe_upload_name("virus.exe")
    with pytest.raises(security.UnsafePath):
        security.safe_upload_name("sin_extension")


def test_validate_settings_rejects_unknown_keys_and_bad_theme():
    assert security.validate_settings({"theme": "dark", "cleanup_source": 1}) == {
        "theme": "dark", "cleanup_source": True}
    with pytest.raises(ValueError):
        security.validate_settings({"out_dir": "x", "evil": True})
    with pytest.raises(ValueError):
        security.validate_settings({"theme": "neon"})


def test_host_and_origin_guards():
    assert security.host_ok("127.0.0.1:8502")
    assert security.host_ok("localhost")
    assert not security.host_ok("evil.example")
    assert security.origin_ok("http://localhost:8502")
    assert not security.origin_ok("https://evil.example")
    assert security.origin_ok(None)  # clientes sin Origin


@pytest.fixture
def server_port(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "OUT", tmp_path)
    monkeypatch.setattr(config, "WEB", Path(__file__).resolve().parent.parent / "web")
    monkeypatch.setitem(state.STATE, "video", None)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=2)


def _get(port, path, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", path, headers=headers or {})
    response = conn.getresponse()
    body = response.read()
    result = (response.status, dict(response.getheaders()), body)
    conn.close()
    return result


def test_clip_endpoint_rejects_traversal(server_port, tmp_path):
    (tmp_path.parent / "outside.mp4").write_bytes(b"outside")
    status, _, _ = _get(server_port, "/video/clip?name=..%2Foutside.mp4")
    assert status == 400


def test_clip_endpoint_supports_suffix_range_and_correct_mime(server_port):
    clip = Path(config.OUT) / "clip.mp4"
    clip.write_bytes(b"0123456789")
    status, headers, body = _get(server_port, "/video/clip?name=clip.mp4",
                                 {"Range": "bytes=-4"})
    assert status == 206
    assert body == b"6789"
    assert headers["Content-Type"] == "video/mp4"
    assert headers["Content-Range"] == "bytes 6-9/10"


def test_clip_endpoint_returns_416_for_impossible_range(server_port):
    (Path(config.OUT) / "clip.mp4").write_bytes(b"0123456789")
    status, headers, _ = _get(server_port, "/video/clip?name=clip.mp4",
                              {"Range": "bytes=99-"})
    assert status == 416
    assert headers["Content-Range"] == "bytes */10"


def test_host_header_is_checked(server_port):
    status, _, _ = _get(server_port, "/api/state", {"Host": "evil.example"})
    assert status == 403


def test_post_without_body_keeps_working(server_port):
    """The frontend calls /api/reactivate and /api/cache/clear without Content-Type."""
    conn = http.client.HTTPConnection("127.0.0.1", server_port, timeout=5)
    conn.request("POST", "/api/reactivate")
    response = conn.getresponse()
    assert response.status == 200
    response.read()
    conn.close()
