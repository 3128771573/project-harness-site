"""HTTP checks for the isolated candidate and the published origin."""
import base64
import json
import socket
import ssl
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(url, *, host=None, path="", body=None):
    headers = {"User-Agent": "Harness security acceptance"}
    if host:
        headers["Host"] = host
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request(url + path, headers=headers, data=None if body is None else json.dumps(body).encode())
    # Only the isolated candidate has a Docker-only DNS name outside the certificate.
    handlers = [NoRedirect(), ProxyHandler({})]
    if url.startswith("https://web"):
        handlers.append(HTTPSHandler(context=ssl._create_unverified_context()))
    try:
        response = build_opener(*handlers).open(req, timeout=8)
    except HTTPError as error:
        response = error
    with response:
        return response.status, response.headers, response.read()


def verify(http, https, loopback, candidate, version="0.23.0"):
    for host in ("platformharness.ltd", "www.platformharness.ltd", "test.platformharness.ltd", "s.platformharness.ltd", "status.platformharness.ltd"):
        expected = "platformharness.ltd" if host.startswith("www.") else host
        status, headers, _ = request(http, host=host, path="/health-check?q=1")
        assert status == 308 and headers["Location"] == f"https://{expected}/health-check?q=1", (host, status)
    assert request(http, path="/.well-known/acme-challenge/check-not-present")[0] == 404
    status, headers, body = request(https)
    assert status == 200 and headers["Strict-Transport-Security"].startswith("max-age=")
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'self'" in headers["Content-Security-Policy"]
    assert request(loopback, path="/")[0] == 200
    assert json.loads(request(loopback, path="/api/v1/health")[2])["version"] == version
    if version == "0.25.0":
        assert request(https, path="/login")[0] == 200
        assert request(https, path="/api/v1/auth/passkeys/options", body={})[0] == 403
        assert request(https, path="/api/v1/user/security/passkeys")[0] == 401
    status, headers, body = request(https, path="/avatar-placeholder.png")
    assert status == 200 and body.startswith(b"\x89PNG\r\n\x1a\n"), ("avatar placeholder", status)
    for path in ("/uploads", "/uploads/avatars/no-such-file.png", "/uploads/records/test.png", "/uploads/avatars/test.html"):
        status, headers, _ = request(https, path=path)
        assert status == 404 and headers["X-Content-Type-Options"] == "nosniff", (path, status)
    if candidate:
        status, headers, body = request(https, path="/uploads/avatars/test.png")
        assert status == 200 and headers.get_content_type() == "image/png" and body.startswith(b"\x89PNG")
        assert headers["Cross-Origin-Resource-Policy"] == "same-origin"
        assert headers["Referrer-Policy"] == "no-referrer"
        assert any("sandbox" in value for value in headers.get_all("Content-Security-Policy"))
        status, headers, raw = request(loopback, path="/api/v1/auth/challenge", body={})
        assert status == 200 and "no-store" in headers.get_all("Cache-Control")
        image = json.loads(raw)["image"].removeprefix("data:image/png;base64,")
        assert base64.b64decode(image).startswith(b"\x89PNG")
    print("HTTPS redirects, ACME exception, private loopback, headers and uploads passed", flush=True)


if __name__ == "__main__":
    candidate = sys.argv[4] == "candidate"
    if not candidate:
        resolve = socket.getaddrinfo

        def origin_address(host, *args, **kwargs):
            return resolve("127.0.0.1" if host == "platformharness.ltd" else host, *args, **kwargs)

        socket.getaddrinfo = origin_address
    verify(*sys.argv[1:4], candidate, *sys.argv[5:6])
