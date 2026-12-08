"""
FastAPI server for the Bill Summarizer.

Serves:
- GET /            - Web UI (frontend/index.html)
- POST /api/analyze - Analyze a bill (text, an official bill URL, or an uploaded PDF)
- GET /api/health  - Health check

Run with:
    python main.py

Or with uvicorn directly, on loopback:
    uvicorn main:app --host 127.0.0.1 --port 8000

A bind address other than 127.0.0.1, ::1, or localhost requires
APP_ACCESS_TOKEN (at least 16 characters). Loopback does not.
Use `python main.py` for that check. Uvicorn's own --host is not visible here.

AVATAR_INVITE_MODE=1 adds a per-tester invite cookie on top of those checks.
It does not replace the LAN token, the Host allowlist, or the Origin check.
"""

from __future__ import annotations

import functools
import hmac
import ipaddress
import os
import sqlite3
import sys
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env", override=True)

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend import (
    audit,
    avatar,
    bills as bills_mod,
    chamber,
    config,
    comparison,
    conflict,
    extractors,
    invites,
    llm,
    population,
    profile as profile_mod,
    questionnaire,
    signing,
    summarizer,
    tenant,
    vote_analysis,
)
from backend.bill_fetch import BillSourceError
from backend.storage import CorruptStateError

# Resolve frontend directory relative to project root
PROJECT_ROOT = Path(__file__).parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
LANDING_DIR = PROJECT_ROOT / "landing"

# ── LAN access token, browser guards, startup banner ─────────────────────────
#
# Loopback (127.0.0.1, ::1, localhost) does not need a token. Host and Origin
# are still checked against an allowlist, so a DNS-rebind to some other name
# is rejected. Anyone else on this machine can still open the loopback address.
# Any other bind address refuses to start until APP_ACCESS_TOKEN is at least
# 16 characters, and then every /api request must send that token.

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
MIN_ACCESS_TOKEN_CHARS = 16
RATE_LIMIT = 10
RATE_WINDOW_SECONDS = 60.0
RATE_LIMIT_MAX_IPS = 10_000
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)
# HTTP routes that spend a model call. One shared per-IP bucket covers all of them.
# When AVATAR_INVITE_MODE is on, the same list is where an invite's bill and
# model-call budget is reserved. There is no second limiter.
# POST /api/analyze spends a call for pasted text, an uploaded PDF, and the
# official bill-link field (the URL is fetched, then analyzed like a file).
# Backend callers behind those routes:
#   comparison.analyze_for_api -> summarizer (llm.get_provider / llm.resolve)
#   avatar.cast_vote -> llm.resolve for the primary vote, the checker pass, and drift
#   chamber.tag_sections -> llm.resolve
#   conflict.detect_conflicts -> llm.resolve
#   _freeze_and_analyze calls analyze_for_api and, when configured, detect_conflicts
SPENDING_ROUTES = (
    "POST /api/analyze",
    "POST /api/avatar/vote",
    "POST /api/bills/{bill_id}/vote",
    "POST /api/bills/{bill_id}/endorse",
    "POST /api/bills/{bill_id}/simulate-endorsements",
)
_JSON_MEDIA = "application/json"
_UPLOAD_MEDIA = "multipart/form-data"
_STATE_CHANGING = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_JSON_EXACT = frozenset({
    "/api/profile",
    "/api/profile/delegates",
    "/api/avatar/vote",
    "/api/avatar/override",
    "/api/bills",
    "/api/population/regenerate",
})

# Address and port `python main.py` resolved. Loopback port 8000 until main()
# sets them, so the default process does not require a token.
bind_host = "127.0.0.1"
bind_port = 8000

_rate_lock = threading.Lock()

# API handlers are plain `def` so FastAPI runs them in a worker thread and a
# minutes-long model call does not stall other requests. Read-modify-write on
# the JSON stores is serialized here instead. A fixed set of striped locks
# keeps memory bounded however many bill ids clients send.
_STATE_LOCKS = tuple(threading.Lock() for _ in range(64))


def _state_lock(key: str) -> threading.Lock:
    return _STATE_LOCKS[hash(key) % len(_STATE_LOCKS)]


def _serialized(key_of):
    """Run the handler while holding the lock for ``key_of(kwargs)``."""

    def decorate(handler):
        @functools.wraps(handler)
        def wrapper(*args, **kwargs):
            with _state_lock(key_of(kwargs)):
                return handler(*args, **kwargs)

        return wrapper

    return decorate


_profile_serialized = _serialized(lambda kwargs: "profile")
_bill_serialized = _serialized(lambda kwargs: f"bill:{kwargs.get('bill_id')}")
_rate_hits: OrderedDict[str, list[float]] = OrderedDict()


def is_loopback_host(host: str) -> bool:
    """True only for 127.0.0.1, ::1, and localhost. Comparison is case-insensitive."""
    return host.strip().lower() in LOOPBACK_HOSTS


def configured_access_token() -> str:
    """The shared LAN token, with surrounding whitespace removed. May be empty."""
    return os.environ.get("APP_ACCESS_TOKEN", "").strip()


def access_token_required(host: str | None = None) -> bool:
    """A non-loopback bind requires the token. Loopback never does."""
    chosen = bind_host if host is None else host
    return not is_loopback_host(chosen)


def access_token_startup_error(host: str) -> str:
    """Tell the operator how to set a token. Never includes the token or a key."""
    return (
        f"Refusing to start: {host} is not a loopback address.\n"
        "Loopback is only 127.0.0.1, ::1, or localhost. It does not need a token;\n"
        "Host and Origin checks still apply. Anyone else on this machine can reach it.\n"
        "Set APP_ACCESS_TOKEN to a random value of at least 16 characters, then start again.\n"
        "Generate one with:\n"
        '  python3 -c "import secrets;print(secrets.token_urlsafe(24))"\n'
        "Example:\n"
        f"  APP_ACCESS_TOKEN='<paste the token>' python main.py --host {host}"
    )


def ensure_access_token(host: str) -> None:
    """Exit before the process listens when a non-loopback bind has no usable token."""
    if is_loopback_host(host):
        return
    if len(configured_access_token()) >= MIN_ACCESS_TOKEN_CHARS:
        return
    print(access_token_startup_error(host), file=sys.stderr, flush=True)
    raise SystemExit(1)


def lan_ipv4_addresses() -> list[str]:
    """IPv4 addresses a phone on this LAN can open. Empty when none are found."""
    import socket

    found: list[str] = []

    def add(ip: str) -> None:
        if not ip or ip.startswith("127.") or ip == "0.0.0.0" or ip in found:
            return
        found.append(ip)

    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            # UDP connect picks the default route address and does not send a packet.
            probe.connect(("192.0.2.1", 9))
            add(probe.getsockname()[0])
        finally:
            probe.close()
    except OSError:
        pass
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        infos = []
    for info in infos:
        try:
            add(info[4][0])
        except (IndexError, TypeError):
            continue
    return found


def phone_urls(host: str, port: int) -> list[str]:
    """URLs to open from a phone. A wildcard bind is expanded to LAN addresses."""
    cleaned = host.strip()
    if cleaned.lower() in {"0.0.0.0", "::", "[::]"}:
        addresses = lan_ipv4_addresses()
        if not addresses:
            return [f"http://<this-computer-lan-ip>:{port}"]
        return [f"http://{ip}:{port}" for ip in addresses]
    shown = cleaned
    if ":" in cleaned and not cleaned.startswith("["):
        shown = f"[{cleaned}]"
    return [f"http://{shown}:{port}"]


def format_lan_banner(host: str, port: int, urls: list[str] | None = None) -> str:
    """Boxed warning for stderr. Names the bind address and phone URLs.

    Does not read or include APP_ACCESS_TOKEN or any API key.
    """
    chosen = phone_urls(host, port) if urls is None else list(urls)
    lines = [
        "WARNING: Avatar Democracy is listening beyond loopback.",
        f"Bind address: {host}:{port}",
        "Open from a phone on this network:",
        *[f"  {url}" for url in chosen],
        "Anyone on this network who has the token can run analyses that spend the configured API keys.",
        "Use this only on a trusted private network.",
        "Never use it on public Wi-Fi.",
        "Press Ctrl+C to stop.",
    ]
    width = max(len(line) for line in lines)
    border = "+" + ("-" * (width + 2)) + "+"
    body = [f"| {line.ljust(width)} |" for line in lines]
    return "\n".join([border, *body, border])


def machine_host_names() -> set[str]:
    """This machine's hostname and FQDN, lowercased, without a trailing dot."""
    import socket

    names: set[str] = set()
    for lookup in (socket.gethostname, socket.getfqdn):
        try:
            value = lookup()
        except OSError:
            continue
        if value:
            names.add(value.strip().lower().rstrip("."))
    return names


def lan_interface_ips() -> list[str]:
    """IPv4 and IPv6 addresses of this machine, excluding loopback."""
    found = list(lan_ipv4_addresses())
    import socket

    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET6)
    except OSError:
        infos = []
    for info in infos:
        try:
            ip = str(info[4][0]).split("%", 1)[0]
        except (IndexError, TypeError, AttributeError):
            continue
        if ip and ip != "::1" and ip not in found:
            found.append(ip)
    return found


def extra_allowed_hosts() -> set[str]:
    """Hostnames from ALLOWED_HOSTS. Commas separate them. `*` is not a wildcard."""
    names: set[str] = set()
    for part in os.environ.get("ALLOWED_HOSTS", "").split(","):
        item = part.strip().lower().rstrip(".")
        if item.startswith("[") and item.endswith("]"):
            item = item[1:-1]
        if item:
            names.add(item)
    return names


def allowed_host_names() -> set[str]:
    """Names the browser may put in Host and Origin for this bind address.

    Loopback always allows 127.0.0.1, localhost, and ::1. A LAN bind also
    allows the bound address, each interface address when the bind is
    0.0.0.0 or ::, the machine hostname, and ALLOWED_HOSTS.
    """
    names = {"127.0.0.1", "localhost", "::1"}
    names.update(extra_allowed_hosts())
    if is_loopback_host(bind_host):
        return names
    cleaned = bind_host.strip().lower().strip("[]").rstrip(".")
    if cleaned in {"0.0.0.0", "::"}:
        for ip in lan_interface_ips():
            names.add(ip.strip().lower().rstrip("."))
    elif cleaned:
        names.add(cleaned)
    names.update(machine_host_names())
    return names


def _normalize_hostname(host: str) -> str:
    return host.strip().lower().rstrip(".")


def _parse_host_header(value: str) -> tuple[str, int | None] | None:
    """Split a Host header into (hostname, port or None). None if it is not one host."""
    text = value.strip()
    if not text or any(ch in text for ch in " \t\r\n,\\@"):
        return None
    if text.startswith("["):
        end = text.find("]")
        if end <= 1:
            return None
        host = text[1:end]
        rest = text[end + 1:]
        if rest == "":
            port: int | None = None
        elif rest.startswith(":") and rest[1:].isdigit():
            port = int(rest[1:])
        else:
            return None
    elif text.count(":") > 1:
        return None
    elif ":" in text:
        host, port_text = text.rsplit(":", 1)
        if not port_text.isdigit():
            return None
        port = int(port_text)
    else:
        host = text
        port = None
    if not host or "/" in host:
        return None
    if port is not None and not 0 < port <= 65535:
        return None
    return _normalize_hostname(host), port


def host_header_allowed(values: list[str]) -> bool:
    """One Host header, on the allowlist, with the bound port or no port.

    A second Host header is rejected. X-Forwarded-Host is not read.
    """
    if len(values) != 1:
        return False
    parsed = _parse_host_header(values[0])
    if parsed is None:
        return False
    host, port = parsed
    if port is not None and port != bind_port:
        return False
    return host in allowed_host_names()


def _raw_header_values(request: Request, name: str) -> list[str]:
    """Every value of a header, matched case-insensitively on the raw ASGI name.

    Header names are compared after lowercasing so `Origin` and `origin` are
    the same header. A second copy is not dropped.
    """
    wanted = name.lower().encode("latin-1")
    values: list[str] = []
    for key, value in request.scope.get("headers") or ():
        if not isinstance(key, (bytes, bytearray)):
            continue
        if bytes(key).lower() != wanted:
            continue
        if isinstance(value, (bytes, bytearray)):
            values.append(bytes(value).decode("latin-1"))
        else:
            values.append(str(value))
    return values


def _split_origin(value: str) -> tuple[str, str, int] | None:
    """Parse an Origin or a scheme://host[:port]. None when it is not one origin."""
    text = value.strip()
    if not text or text.lower() == "null":
        return None
    if any(ch in text for ch in " \t\r\n,"):
        return None
    try:
        parts = urlsplit(text)
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        return None
    if parts.username is not None or parts.password is not None:
        return None
    if parts.query or parts.fragment:
        return None
    if parts.path not in {"", "/"}:
        return None
    host = parts.hostname
    if not host:
        return None
    try:
        port = parts.port
    except ValueError:
        return None
    if port is None:
        # An omitted port is the scheme default. Callers may accept that
        # default even when this process is bound to a different port.
        port = 443 if scheme == "https" else 80
    return scheme, host.lower(), port


def _origin_port_accepted(scheme: str, port: int) -> bool:
    """True for the bound port, or for 443 on https and 80 on http.

    A browser sends `https://name` with no port. Behind TLS termination the
    process often listens on another port, such as Railway's `$PORT`, and
    that implicit 443 is still the page's origin.
    """
    if port == bind_port:
        return True
    if scheme == "https":
        return port == 443
    if scheme == "http":
        return port == 80
    return False


def _origin_allowed(request: Request) -> bool:
    """Missing Origin is allowed. A present Origin must name an allowed host.

    The host must be on the allowlist. The port must be the bound port or the
    scheme default (443 for https, 80 for http), including when the browser
    omits it. It is not "Origin equals this request's Host". `null`, a
    different port, a different host, or more than one Origin value is rejected.
    """
    origins = _raw_header_values(request, "origin")
    if not origins:
        return True
    if len(origins) != 1:
        return False
    got = _split_origin(origins[0])
    if got is None:
        return False
    scheme, host, port = got
    if scheme not in {"http", "https"}:
        return False
    if not _origin_port_accepted(scheme, port):
        return False
    return _normalize_hostname(host) in allowed_host_names()


def _media_types(request: Request) -> list[str]:
    types: list[str] = []
    for value in _raw_header_values(request, "content-type"):
        types.append(value.split(";", 1)[0].strip().lower())
    return types


def _is_json_path(path: str) -> bool:
    if path in _JSON_EXACT:
        return True
    parts = [part for part in path.split("/") if part]
    if (
        len(parts) == 5
        and parts[0] == "api"
        and parts[1] == "profile"
        and parts[2] == "delegates"
        and parts[4] == "sources"
    ):
        return True
    if (
        len(parts) == 4
        and parts[0] == "api"
        and parts[1] == "bills"
        and parts[3] in {"versions", "simulate-endorsements"}
    ):
        return True
    return False


def _expected_media_type(method: str, path: str) -> str | None:
    """JSON endpoints require application/json. The upload endpoint requires multipart."""
    if method not in {"POST", "PUT", "PATCH"}:
        return None
    if path == "/api/analyze":
        return _UPLOAD_MEDIA
    if _is_json_path(path):
        return _JSON_MEDIA
    return None


def is_spending_request(method: str, path: str) -> bool:
    """True for every POST that can call a model. They share one rate-limit bucket."""
    if method != "POST":
        return False
    if path in {"/api/analyze", "/api/avatar/vote"}:
        return True
    parts = [part for part in path.split("/") if part]
    return (
        len(parts) == 4
        and parts[0] == "api"
        and parts[1] == "bills"
        and parts[3] in {"vote", "endorse", "simulate-endorsements"}
    )


def invite_admission_cost(method: str, path: str) -> tuple[int, int]:
    """Bills and model-call credits reserved when an invite spending request is admitted.

    ``(0, 0)`` when the request is not a spending route. Analyze (pasted text,
    an upload, or an official URL — all this path) reserves one bill and one
    model call, plus a second model call when a comparison provider is
    configured. Every other spending route reserves one model call and no bill.
    The reserve happens in ``guard_api_request`` next to the shared per-IP limit.
    """
    if not is_spending_request(method, path):
        return 0, 0
    if path == "/api/analyze":
        calls = 2 if comparison.comparison_configured() else 1
        return 1, calls
    return 0, 1


def reset_rate_limits() -> None:
    """Drop the in-memory counters. Tests use this so cases stay independent."""
    with _rate_lock:
        _rate_hits.clear()


def _client_ip(request: Request) -> str:
    """The client address uvicorn reports.

    Headers are not read here. When the socket peer is a proxy named in
    TRUSTED_PROXY_IPS, uvicorn has already replaced this with the address from
    X-Forwarded-For; any other peer's forwarding headers are ignored.
    """
    client = request.client
    if client is None or not client.host:
        return "unknown"
    return client.host


def _prune_rate_limits(now: float) -> None:
    cutoff = now - RATE_WINDOW_SECONDS
    expired = []
    for ip, hits in _rate_hits.items():
        hits[:] = [stamp for stamp in hits if stamp > cutoff]
        if not hits:
            expired.append(ip)
    for ip in expired:
        _rate_hits.pop(ip, None)


def _rate_limited(request: Request) -> bool:
    """Shared LAN limit: RATE_LIMIT spending posts per minute for one client IP.

    The map keeps at most RATE_LIMIT_MAX_IPS addresses and drops the least
    recently seen one past that. Expired timestamps are removed first.
    """
    ip = _client_ip(request)
    now = time.monotonic()
    with _rate_lock:
        _prune_rate_limits(now)
        hits = _rate_hits.get(ip)
        if hits is None:
            while len(_rate_hits) >= RATE_LIMIT_MAX_IPS:
                _rate_hits.popitem(last=False)
            hits = []
            _rate_hits[ip] = hits
        else:
            _rate_hits.move_to_end(ip)
        if len(hits) >= RATE_LIMIT:
            return True
        hits.append(now)
        return False


def _presented_token_ok(request: Request) -> bool:
    """True only when the single X-Access-Token header matches, via compare_digest.

    The query string is ignored. Zero headers, or more than one, does not match.
    A token shorter than 16 characters is never accepted.
    """
    expected = configured_access_token()
    if len(expected) < MIN_ACCESS_TOKEN_CHARS:
        return False
    presented = _raw_header_values(request, "x-access-token")
    if len(presented) != 1:
        return False
    try:
        got = presented[0].encode("utf-8")
        want = expected.encode("utf-8")
    except UnicodeError:
        return False
    return hmac.compare_digest(got, want)


def _deny(status: int, detail: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status, headers=headers)


def _reserve_invite_budget(request: Request) -> JSONResponse | None:
    """Reserve this invite's budget for a spending route. None means it was reserved.

    Called only from the spending branch of ``guard_api_request``. A revoked
    or expired invite fails closed with the same 403 as a missing cookie.
    """
    record = getattr(request.state, "invite", None)
    if not isinstance(record, invites.Invite):
        return _deny(403, "Forbidden")
    bills, calls = invite_admission_cost(request.method, request.url.path)
    try:
        outcome = invites.try_reserve(record.id, bills, calls)
    except (invites.InvitePathError, sqlite3.Error):
        return _deny(403, "Forbidden")
    if outcome == "ok":
        # Settled against actual model calls after the handler runs.
        request.state.invite_reserved = (record.id, bills, calls)
        return None
    if outcome == "bills":
        return _deny(429, "Invite bill budget exhausted")
    if outcome == "daily":
        return _deny(429, "Invite daily bill limit reached. It resets at UTC midnight.")
    if outcome == "calls":
        return _deny(429, "Invite model-call budget exhausted")
    return _deny(403, "Forbidden")


def _settle_invite_budget(request: Request, status: int) -> None:
    """Swap the admission reservation for what the request actually spent.

    Model calls are charged as observed on this request (issues #5 and #6).
    A reserved bill is returned only when the request failed and no model
    was called, so nothing was analyzed. A settle failure is logged and the
    reservation stands, which errs toward charging, never toward free calls.
    """
    reserved = getattr(request.state, "invite_reserved", None)
    if not reserved:
        return
    request.state.invite_reserved = None
    invite_id, bills, calls = reserved
    used_calls, _tokens = llm.snapshot_request_usage()
    try:
        invites.settle(
            invite_id,
            reserved_bills=bills,
            reserved_calls=calls,
            used_calls=used_calls,
            refund_bills=status >= 400 and used_calls == 0,
        )
    except (invites.InvitePathError, sqlite3.Error, ValueError):
        print("invite budget settle failed; the reservation stands", file=sys.stderr)


# Multipart framing around the file: boundaries, part headers, the other fields.
_UPLOAD_OVERHEAD_BYTES = 64 * 1024


def _declared_body_too_large(request: Request) -> bool:
    """True when Content-Length announces more than an upload may be.

    A missing or unreadable length is left to the capped read in the handler.
    """
    values = _raw_header_values(request, "content-length")
    if len(values) != 1:
        return False
    try:
        declared = int(values[0].strip())
    except ValueError:
        return False
    return declared > extractors.MAX_UPLOAD_BYTES + _UPLOAD_OVERHEAD_BYTES


def guard_api_request(request: Request) -> Response | None:
    """Block a bad request. None means the route may run.

    Host is checked on every route, including pages, before Origin and before
    either credential. When invite mode is on, every route except static files,
    the public landing assets, and the token landing needs a valid invite
    cookie. ``/`` is exempt here so the route can serve the public page or the
    prototype. A LAN access token does not take the place of an invite. A
    non-loopback bind still requires X-Access-Token on /api, and the shared
    per-IP limit still runs on spending routes. Invite budgets are reserved
    in that same spending branch.
    """
    if not host_header_allowed(_raw_header_values(request, "host")):
        return _deny(421, "Misdirected Request")
    path = request.url.path
    if invites.invite_mode_enabled() and not invites.request_is_exempt(request.method, path):
        try:
            record = invites.authenticate_cookie(request)
        except invites.InvitePathError:
            record = None
        if record is None:
            if path == "/api" or path.startswith("/api/"):
                return _deny(403, "Forbidden")
            return invites.denied_page()
        request.state.invite = record
    if path != "/api" and not path.startswith("/api/"):
        return None
    if access_token_required() and not _presented_token_ok(request):
        # Same body for a missing header and a wrong header.
        return _deny(401, "Unauthorized")
    if request.method in _STATE_CHANGING and not _origin_allowed(request):
        return _deny(403, "Forbidden")
    expected = _expected_media_type(request.method, path)
    if expected is not None:
        types = _media_types(request)
        if not types or any(media != expected for media in types):
            return _deny(415, "Unsupported Media Type")
    if request.method == "POST" and path == "/api/analyze" and _declared_body_too_large(request):
        # Refuse before the multipart body is parsed or any budget is reserved.
        return JSONResponse(
            {"detail": extractors.MSG_UPLOAD_TOO_BIG, "code": "too_big"}, status_code=413,
        )
    if is_spending_request(request.method, path):
        if access_token_required() and _rate_limited(request):
            return _deny(429, "Too Many Requests", {"Retry-After": str(int(RATE_WINDOW_SECONDS))})
        if invites.invite_mode_enabled():
            blocked = _reserve_invite_budget(request)
            if blocked is not None:
                return blocked
    return None


def _with_security_headers(response: Response) -> Response:
    response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    if invites.invite_mode_enabled():
        response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


app = FastAPI(
    title="Bill Summarizer",
    description="Plain-language summaries and red-flag detection for legislative bills.",
    version="0.1.0",
)



@app.exception_handler(CorruptStateError)
async def corrupt_state(_request: Request, exc: CorruptStateError) -> JSONResponse:
    """A saved file could not be read. Say so plainly; the file is left untouched."""
    return JSONResponse({"detail": str(exc), "code": "corrupt_state"}, status_code=500)

# Serve frontend static files (CSS, JS) at /static/*
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.middleware("http")
async def reject_untrusted_api_requests(request: Request, call_next):
    """Host allowlist, invite cookie, LAN token, origin, content type, and budgets.

    The per-IP rate limit and the per-invite budget both run inside
    ``guard_api_request`` on spending routes. The usage log is appended here
    after that decision, and only for a request that already presented a
    valid invite. The raw token is not logged.
    """
    usage_token = llm.begin_request_usage()
    scope_token = None
    audit_token = None
    tenant_token = None
    try:
        blocked = guard_api_request(request)
        if blocked is not None:
            invites.record_request(request, blocked.status_code, blocked, llm.snapshot_request_usage())
            return _with_security_headers(blocked)
        record = getattr(request.state, "invite", None)
        if invites.invite_mode_enabled() and isinstance(record, invites.Invite):
            try:
                root = invites.resolve_data_dir()
            except invites.InvitePathError:
                denied = invites.denied_page()
                invites.record_request(request, denied.status_code, denied, llm.snapshot_request_usage())
                return _with_security_headers(denied)
            scope_token = profile_mod.push_scope(record.id, root)
            audit_token = audit.push_scope(record.id, root)
            # Bills stay shared between testers by design. Endorsements are
            # recorded under each tester's own invite id, not one shared "local".
            tenant_token = tenant.push_scope(record.id)
        try:
            response = await call_next(request)
        except Exception:
            _settle_invite_budget(request, 500)
            raise
        _settle_invite_budget(request, response.status_code)
        invites.record_request(request, response.status_code, response, llm.snapshot_request_usage())
        return _with_security_headers(response)
    finally:
        if scope_token is not None:
            profile_mod.reset_scope(scope_token)
        if audit_token is not None:
            audit.reset_scope(audit_token)
        if tenant_token is not None:
            tenant.reset_scope(tenant_token)
        llm.end_request_usage(usage_token)


class AnalyzeTextRequest(BaseModel):
    """Request body for analyzing pasted text."""

    text: str
    source_url: Optional[str] = None


def _is_model_text_error(exc: ValueError) -> bool:
    """True when the model text failed JSON parsing or the analysis schema.

    A provider ValueError, such as the Anthropic SDK requiring streaming, is
    not model text and must not be reported as unparseable output.
    """
    text = str(exc)
    return text.startswith("Could not parse") or text.startswith("Analysis JSON failed schema")


def _output_status(exc: ValueError) -> int:
    return 502 if _is_model_text_error(exc) else 500


def _output_detail(exc: ValueError) -> str:
    if _is_model_text_error(exc):
        return f"Analysis produced unparseable output: {exc}"
    return f"Analysis failed: {exc}"


def _serve(filename: str) -> FileResponse:
    page = FRONTEND_DIR / filename
    if not page.exists():
        raise HTTPException(status_code=500, detail=f"Frontend file missing: {filename}")
    return FileResponse(page)


def _serve_home() -> FileResponse:
    """Prototype home. In invite mode the body depends on the cookie, so do not cache it."""
    response = _serve("index.html")
    if invites.invite_mode_enabled():
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Vary"] = "Cookie"
    return response


def _landing_asset(name: str, media_type: str) -> FileResponse:
    path = (LANDING_DIR / name).resolve()
    if path.parent != LANDING_DIR.resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="Not Found")
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"},
    )


def _public_landing() -> FileResponse:
    page = LANDING_DIR / "index.html"
    if not page.is_file():
        raise HTTPException(status_code=500, detail="Landing file missing")
    return FileResponse(
        page,
        media_type="text/html; charset=utf-8",
        headers={
            "Cache-Control": "no-store",
            "Vary": "Cookie",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.get("/landing/style.css", include_in_schema=False)
def landing_style() -> FileResponse:
    return _landing_asset("style.css", "text/css; charset=utf-8")


@app.get("/landing/favicon.svg", include_in_schema=False)
def landing_icon() -> FileResponse:
    return _landing_asset("favicon.svg", "image/svg+xml")


@app.get("/")
async def root(request: Request) -> Response:
    """Prototype home, or the public page when invite mode has no valid invite.

    A token query is still the invite exchange. A valid token redirects here
    without the token, and the next request opens the prototype. A token that
    does not match does not open the prototype and does not set a cookie.
    """
    if not invites.invite_mode_enabled():
        return _serve("index.html")
    if request.query_params.getlist("token"):
        return invites.landing(request, serve_index=_serve_home)
    try:
        record = invites.authenticate_cookie(request)
    except invites.InvitePathError:
        record = None
    if record is None:
        return _public_landing()
    request.state.invite = record
    return _serve_home()


@app.get("/invite")
async def invite_landing(request: Request) -> Response:
    """Token landing alias. With invite mode off this is not a page."""
    if not invites.invite_mode_enabled():
        raise HTTPException(status_code=404, detail="Not Found")
    return invites.landing(request, serve_index=None, redirect_path="/")


@app.get("/analyze")
async def analyze_page() -> FileResponse:
    """Serve the bill analyzer UI."""
    return _serve("analyze.html")


@app.get("/avatar")
async def avatar_page() -> FileResponse:
    """Serve the Avatar setup UI."""
    return _serve("avatar.html")


@app.get("/vote")
async def vote_page() -> FileResponse:
    """Serve the voting UI."""
    return _serve("vote.html")


@app.get("/history")
async def history_page() -> FileResponse:
    """Serve the audit-log UI."""
    return _serve("history.html")


@app.get("/bills")
async def bills_page() -> FileResponse:
    """Serve the bill-lifecycle UI."""
    return _serve("bills.html")


@app.get("/chamber")
async def chamber_page() -> FileResponse:
    """Serve the Proxy Chamber population dashboard."""
    return _serve("chamber.html")


@app.get("/manifest.webmanifest")
async def web_manifest() -> FileResponse:
    """Web app manifest so a phone can add the UI to its home screen."""
    path = FRONTEND_DIR / "manifest.webmanifest"
    if not path.exists():
        raise HTTPException(status_code=500, detail="Frontend file missing: manifest.webmanifest")
    return FileResponse(path, media_type="application/manifest+json")


@app.get("/sw.js")
async def service_worker() -> FileResponse:
    """Static-shell service worker. It does not cache /api."""
    path = FRONTEND_DIR / "sw.js"
    if not path.exists():
        raise HTTPException(status_code=500, detail="Frontend file missing: sw.js")
    return FileResponse(
        path,
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/api/health")
def health() -> dict:
    """Health check. Reports whether the configured LLM provider has a credential.

    With the default Anthropic provider this is whether ANTHROPIC_API_KEY is set.
    Comparison fields name the configured provider and model only. The response
    never includes an API key or any other secret.
    """
    configured = comparison.comparison_configured()
    provider = (config.COMPARISON_PROVIDER or "").strip().lower() if configured else ""
    model = (config.COMPARISON_MODEL or "").strip() if configured else ""
    return {
        "status": "ok",
        "api_key_configured": llm.credentials_configured(),
        "comparison_configured": configured,
        "comparison_provider": provider,
        "comparison_model": model,
        "comparison_key_configured": bool(provider) and llm.credentials_configured(provider),
    }


@app.post("/api/analyze")
def analyze(
    text: Optional[str] = Form(None),
    url: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
) -> JSONResponse:
    """
    Analyze a bill from text, an official bill link, or an uploaded PDF.

    Provide exactly one of:
    - text: Pasted bill text
    - url: https URL on the official-source allowlist (HTML, PDF, or plain text)
    - file: Uploaded PDF

    The url field is fetched by backend.bill_fetch and then analyzed through
    the same pipeline as an uploaded file. Any other host is a 400.

    A bill-link failure returns ``detail`` (the message the page shows) and
    ``code`` (a short token). A site that blocks automatic fetching uses
    ``source_blocked``, ``redirect_loop``, or ``too_many_redirects``.

    Returns the structured analysis as JSON.
    """
    # Count provided inputs
    sources_provided = sum(x is not None and x != "" for x in [text, url, file])

    if sources_provided == 0:
        raise HTTPException(
            status_code=400,
            detail="Provide one of: text, url, or file",
        )
    if sources_provided > 1:
        raise HTTPException(
            status_code=400,
            detail="Provide only one of: text, url, or file (not multiple)",
        )

    # Extract text from whichever source was provided
    try:
        if text:
            bill_text = extractors.extract_text(text, source_type="text")
        elif url:
            bill_text = extractors.extract_text(url, source_type="url")
        elif file:
            # Read one byte past the cap so an oversized file is detected
            # without reading all of it (issue #10).
            content = file.file.read(extractors.MAX_UPLOAD_BYTES + 1)
            if len(content) > extractors.MAX_UPLOAD_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"detail": extractors.MSG_UPLOAD_TOO_BIG, "code": "too_big"},
                )
            bill_text = extractors.extract_text(content, source_type="pdf")
        else:
            # Should never reach here due to checks above
            raise HTTPException(status_code=400, detail="No source provided")
    except BillSourceError as e:
        return JSONResponse(
            status_code=e.status_code,
            content={"detail": e.detail, "code": e.code},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Could not extract bill text: {str(e)}",
        ) from e

    if not bill_text or len(bill_text.strip()) < extractors.MIN_BILL_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Extracted text is too short ({len(bill_text)} chars). "
            "The source may not contain a bill or extraction failed.",
        )

    # Run the analysis
    try:
        analysis = comparison.analyze_for_api(bill_text)
    except summarizer.BillOversizeError as e:
        # The cap refused the bill before any model call. 413, not a parse error.
        raise HTTPException(status_code=413, detail=str(e)) from e
    except llm.LLMTruncatedError as e:
        # A cut-off reply is not unparseable JSON. Say so.
        raise HTTPException(status_code=502, detail=str(e)) from e
    except RuntimeError as e:
        # Configuration errors (missing API key)
        raise HTTPException(status_code=500, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=_output_status(e), detail=_output_detail(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {str(e)}",
        ) from e

    if isinstance(analysis, dict):
        try:
            signing.sign(analysis)
        except (signing.SigningUnavailable, ValueError) as e:
            # Unsigned analyses still display; a vote on one abstains.
            print(f"analysis not signed: {e}", file=sys.stderr)
    body: dict = {
        "success": True,
        "analysis": analysis,
        "source_chars": len(bill_text),
    }
    # Same object as analysis["model_comparison"] when a second family ran.
    # Omitted entirely when comparison is not configured.
    if isinstance(analysis, dict) and "model_comparison" in analysis:
        body["model_comparison"] = analysis["model_comparison"]
    llm.absorb_reported_usage(body)
    return JSONResponse(content=body)


# ── Avatar: profile configuration ────────────────────────────────────────────


class ProfileRequest(BaseModel):
    """Create or update the citizen's compass + values."""

    questionnaire_answers: dict[str, int] = {}
    values: str = ""


class DelegateRequest(BaseModel):
    issue_area: str
    name: str
    note: str = ""


@app.get("/api/questionnaire")
def get_questionnaire() -> dict:
    """The seeding questionnaire (statements + scale + axis labels)."""
    return questionnaire.public_questionnaire()


@app.get("/api/profile")
def get_profile() -> JSONResponse:
    """Return the stored profile, or null if none configured yet."""
    p = profile_mod.load_profile()
    return JSONResponse(content={"profile": p.to_dict() if p else None})


@app.post("/api/profile")
@_profile_serialized
def put_profile(req: ProfileRequest) -> JSONResponse:
    """
    Create or update the citizen's compass and values. Delegates are managed
    separately (they have asymmetric rate-limits). Preserves existing delegates.
    """
    existing = profile_mod.load_profile()
    is_new = existing is None
    p = existing or profile_mod.CitizenProfile()

    try:
        answers = questionnaire.clean_answers(req.questionnaire_answers)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    p.questionnaire_answers = answers
    p.compass = questionnaire.score(p.questionnaire_answers)
    p.values = req.values

    profile_mod.save_profile(p)
    audit.log_event(
        "profile_created" if is_new else "profile_updated",
        {"compass": p.compass, "values_len": len(p.values)},
    )
    return JSONResponse(content={"profile": p.to_dict()})


@app.post("/api/profile/delegates")
@_profile_serialized
def add_delegate(req: DelegateRequest) -> JSONResponse:
    """Add/replace a per-issue delegate. Enters cooling-off before it's followed."""
    p = profile_mod.load_profile()
    if p is None:
        raise HTTPException(status_code=400, detail="Configure your Avatar before adding delegates.")
    try:
        delegate = p.add_delegate(req.issue_area, req.name, req.note)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    profile_mod.save_profile(p)
    audit.log_event("delegate_added", {
        "issue_area": delegate.issue_area,
        "name": delegate.name,
        "active_at": delegate.active_at,
        "cooling_off_seconds": profile_mod.cooling_off_seconds(),
    })
    return JSONResponse(content={"profile": p.to_dict(), "added": delegate.to_dict()})


@app.delete("/api/profile/delegates/{issue_area}")
@_profile_serialized
def revoke_delegate(issue_area: str) -> JSONResponse:
    """Revoke a per-issue delegate immediately."""
    p = profile_mod.load_profile()
    if p is None:
        raise HTTPException(status_code=400, detail="No profile configured.")
    removed = p.revoke_delegate(issue_area)
    if not removed:
        raise HTTPException(status_code=404, detail=f"No delegate for issue area '{issue_area}'.")

    profile_mod.save_profile(p)
    audit.log_event("delegate_revoked", {"issue_area": issue_area.strip().lower()})
    return JSONResponse(content={"profile": p.to_dict()})


class SourceRequest(BaseModel):
    title: str = ""
    text: str


@app.post("/api/profile/delegates/{issue_area}/sources")
@_profile_serialized
def add_delegate_source(issue_area: str, req: SourceRequest) -> JSONResponse:
    """Attach a recorded position to a delegate (grounds the Avatar in evidence)."""
    p = profile_mod.load_profile()
    if p is None:
        raise HTTPException(status_code=400, detail="No profile configured.")
    try:
        src = p.add_source(issue_area, req.title, req.text)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    profile_mod.save_profile(p)
    audit.log_event("delegate_source_added", {
        "issue_area": issue_area.strip().lower(), "title": src["title"],
    })
    return JSONResponse(content={"profile": p.to_dict(), "added": src})


@app.delete("/api/profile/delegates/{issue_area}/sources/{source_id}")
@_profile_serialized
def remove_delegate_source(issue_area: str, source_id: str) -> JSONResponse:
    p = profile_mod.load_profile()
    if p is None:
        raise HTTPException(status_code=400, detail="No profile configured.")
    if not p.remove_source(issue_area, source_id):
        raise HTTPException(status_code=404, detail="Source not found.")
    profile_mod.save_profile(p)
    return JSONResponse(content={"profile": p.to_dict()})


# ── Avatar: voting ────────────────────────────────────────────────────────────


class VoteRequest(BaseModel):
    """A bill analysis (as produced by /api/analyze) for the Avatar to vote on.

    The analysis is client-supplied. The handler checks it against the analysis
    schema and the bill-size cap before the Avatar reads it.
    """

    analysis: dict


class OverrideRequest(BaseModel):
    bill_title: str
    section_id: str
    position: str
    previous_position: str = ""


@app.post("/api/avatar/vote")
def avatar_vote(req: VoteRequest) -> JSONResponse:
    """Cast the citizen's Avatar vote on a bill analysis.

    The body is the analysis JSON only. This route does not fetch a bill and
    does not reserve a bill credit. Invite mode still reserves one model call
    for this request, the same as any other vote. A forged or oversized
    analysis is refused before the model is called.
    """
    # The grounding and comparison marks in this body decide whether the
    # Avatar may vote yes or no. Only an analysis this server signed is trusted.
    verified = signing.verify(req.analysis)
    try:
        analysis = vote_analysis.accept_vote_analysis(req.analysis)
    except vote_analysis.AnalysisRejected as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    p = profile_mod.load_profile()
    if p is None:
        raise HTTPException(
            status_code=400,
            detail="Configure your Avatar first (visit /avatar).",
        )

    if not verified:
        vote = avatar.abstain_unverified(analysis)
        audit.log_event("vote_unverified_analysis", {
            "bill_title": vote.bill_title,
            "sections": len(vote.section_votes),
        })
        return JSONResponse(content={"vote": vote.to_dict()})

    try:
        vote = avatar.cast_vote(analysis, p)
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    except ValueError as e:
        if _is_model_text_error(e):
            detail = f"Avatar produced unparseable output: {e}"
            status = 502
        else:
            detail = f"Vote failed: {e}"
            status = 500
        raise HTTPException(status_code=status, detail=detail) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Vote failed: {e}") from e

    audit.log_event("vote_cast", {
        "bill_title": vote.bill_title,
        "sections": len(vote.section_votes),
        "yes": sum(1 for v in vote.section_votes if v.position == "yes" and not v.needs_human_review),
        "no": sum(1 for v in vote.section_votes if v.position == "no" and not v.needs_human_review),
        "abstain": sum(1 for v in vote.section_votes if v.position == "abstain"),
        "needs_human_review": sum(
            1 for v in vote.section_votes
            if v.needs_human_review and v.position in ("yes", "no")
        ),
    })
    payload = {"vote": vote.to_dict()}
    llm.absorb_reported_usage(payload)
    return JSONResponse(content=payload)


@app.post("/api/avatar/override")
def avatar_override(req: OverrideRequest) -> JSONResponse:
    """Record a citizen override of an Avatar section vote."""
    audit.log_event("vote_overridden", {
        "bill_title": req.bill_title,
        "section_id": req.section_id,
        "from": req.previous_position,
        "to": req.position,
    })
    return JSONResponse(content={"ok": True})


@app.get("/api/audit/verify")
def verify_audit() -> JSONResponse:
    """Recompute the audit hash chain and say whether history was altered."""
    return JSONResponse(content=audit.verify_chain())


@app.get("/api/audit")
def get_audit(limit: int = 200) -> JSONResponse:
    """Return the audit log, newest first."""
    return JSONResponse(content={"events": audit.read_events(limit=limit)})


# ── Bill lifecycle ────────────────────────────────────────────────────────────


class ProposeRequest(BaseModel):
    title: str
    text: str
    scope: str = "ordinary"
    emergency: bool = False


class VersionRequest(BaseModel):
    text: str
    note: str = ""


class SimulateRequest(BaseModel):
    count: int = 1


def _persist_refresh(bill: bills_mod.Bill) -> bills_mod.Bill:
    """Advance the lazy clock on read: open voting, and close it when due."""
    changed = bills_mod.refresh_state(bill)
    if bills_mod.voting_due(bill):
        changed = _close_voting(bill) or changed
    if changed:
        bills_mod.save_bill(bill)
    return bill


def _bill_out(bill: bills_mod.Bill) -> dict:
    """A bill as the current citizen may see it: their own vote, others counted."""
    out = bill.public_dict(tenant.citizen_id())
    # Invite mode: every tester's Avatar votes until the window ends.
    # Local mode: the operator's vote closes the bill at once.
    out["shared_voting"] = invites.invite_mode_enabled()
    return out


def _ensure_tags(bill: bills_mod.Bill) -> dict:
    """The bill's axis tags, computed once and kept on the bill."""
    if bill.section_tags is None:
        bill.section_tags = chamber.tag_sections(bill.analysis)
    return bill.section_tags


def _close_voting(bill: bills_mod.Bill) -> bool:
    """Tally every Avatar vote plus the synthetic population and close the bill.

    Returns True when the bill changed (closed, or a close_error recorded).
    A bill that cannot be tallied yet stays open with close_error set, and the
    close is retried on the next read.
    """
    try:
        if bill.analysis is None:
            bill.analysis = comparison.analyze_for_api(bills_mod.frozen_text(bill))
        tags = _ensure_tags(bill)
    except Exception as exc:
        reason = f"Voting closed, but the bill could not be tallied yet ({type(exc).__name__}). It will be retried."
        changed = bill.close_error != reason
        bill.close_error = reason
        return changed
    untagged = chamber.missing_tags(bill.analysis, tags)
    if untagged:
        # Without tags the population would abstain there and the Avatars alone
        # would decide those sections. Do not record that result.
        bill.section_tags = None
        bill.close_error = (
            "Voting closed, but section(s) " + ", ".join(untagged)
            + " could not be tagged. The tally will be retried."
        )
        return True

    pop = population.load_population()
    votes = list(bill.avatar_votes.values())
    tallies = chamber.aggregate(bill.analysis, votes, pop, tags)
    bill.result = bills_mod.compute_result(tallies, config.SECTION_PASSAGE_RATIO)
    bill.result["population_size"] = len(pop) + len(votes)
    bill.result["avatar_votes"] = len(votes)
    bill.result["section_tags"] = tags
    bill.state = bills_mod.BillState.PASSED if bill.result["passed"] else bills_mod.BillState.FAILED
    bill.close_error = ""

    audit.log_event("bill_voted", {
        "id": bill.id, "title": bill.title,
        "avatar_votes": len(votes),
        "population": bill.result["population_size"],
        "sections_passed": bill.result["sections_passed"],
        "sections_total": bill.result["sections_total"],
    })
    audit.log_event("bill_passed" if bill.result["passed"] else "bill_failed",
                    {"id": bill.id, "title": bill.title})
    return True


@app.get("/api/bills")
def list_bills() -> JSONResponse:
    out = [_bill_out(_persist_refresh(b)) for b in bills_mod.list_bills()]
    return JSONResponse(content={"bills": out})


@app.get("/api/bills/{bill_id}")
@_bill_serialized
def get_bill(bill_id: str) -> JSONResponse:
    bill = bills_mod.load_bill(bill_id)
    if bill is None:
        raise HTTPException(status_code=404, detail="Bill not found")
    return JSONResponse(content={"bill": _bill_out(_persist_refresh(bill))})


@app.post("/api/bills")
def propose_bill(req: ProposeRequest) -> JSONResponse:
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Bill text is required")
    bill = bills_mod.propose(req.title, req.text, req.scope, sponsor=tenant.citizen_id(), emergency=req.emergency)
    bills_mod.save_bill(bill)
    audit.log_event("bill_proposed", {
        "id": bill.id, "title": bill.title, "scope": bill.scope, "emergency": bill.emergency,
    })
    return JSONResponse(content={"bill": _bill_out(bill)})


@app.post("/api/bills/{bill_id}/versions")
@_bill_serialized
def add_bill_version(bill_id: str, req: VersionRequest) -> JSONResponse:
    bill = bills_mod.load_bill(bill_id)
    if bill is None:
        raise HTTPException(status_code=404, detail="Bill not found")
    try:
        bills_mod.add_version(bill, req.text, req.note)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    bills_mod.save_bill(bill)
    return JSONResponse(content={"bill": _bill_out(bill)})


@app.post("/api/bills/{bill_id}/open")
@_bill_serialized
def open_bill(bill_id: str) -> JSONResponse:
    bill = bills_mod.load_bill(bill_id)
    if bill is None:
        raise HTTPException(status_code=404, detail="Bill not found")
    try:
        bills_mod.open_for_endorsement(bill)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    bills_mod.save_bill(bill)
    audit.log_event("bill_opened", {"id": bill.id, "title": bill.title})
    return JSONResponse(content={"bill": _bill_out(bill)})


def _freeze_and_analyze(bill: bills_mod.Bill) -> None:
    """If the bill just crossed its endorsement threshold, freeze it and run the
    neutral analysis once on the frozen text so it's ready when voting opens."""
    if bills_mod.freeze_if_threshold_met(bill):
        audit.log_event("bill_frozen", {
            "id": bill.id, "frozen_version": bill.frozen_version,
            "cooling_off_until": bill.cooling_off_until, "emergency": bill.emergency,
        })
        try:
            bill.analysis = comparison.analyze_for_api(bills_mod.frozen_text(bill))
        except Exception:
            bill.analysis = None  # analysis will be retried lazily at vote time
        if bill.analysis:
            # Tag once now, so closing the shared vote needs no model call.
            try:
                bill.section_tags = chamber.tag_sections(bill.analysis)
            except Exception:
                bill.section_tags = None  # retried at the first vote or at close

        # Cross-bill conflict: compare against already-passed bills.
        if config.CROSS_BILL_CONFLICT_CHECK and bill.analysis:
            try:
                passed = [
                    {"id": b.id, "title": b.title,
                     "summary": (b.analysis or {}).get("plain_summary", "") or b.title}
                    for b in bills_mod.list_bills()
                    if b.state == bills_mod.BillState.PASSED and b.id != bill.id
                ]
                bill.conflicts = conflict.detect_conflicts(bill.analysis, passed)
                if bill.conflicts:
                    audit.log_event("bill_conflict_flagged", {"id": bill.id, "count": len(bill.conflicts)})
            except Exception:
                bill.conflicts = []


@app.post("/api/bills/{bill_id}/endorse")
@_bill_serialized
def endorse_bill(bill_id: str) -> JSONResponse:
    bill = bills_mod.load_bill(bill_id)
    if bill is None:
        raise HTTPException(status_code=404, detail="Bill not found")
    try:
        bills_mod.endorse(bill, tenant.citizen_id())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    audit.log_event("bill_endorsed", {"id": bill.id, "total": bills_mod.total_endorsements(bill)})
    _freeze_and_analyze(bill)
    bills_mod.save_bill(bill)
    payload = {"bill": _bill_out(bill)}
    llm.absorb_reported_usage(payload)
    return JSONResponse(content=payload)


@app.delete("/api/bills/{bill_id}/endorse")
@_bill_serialized
def revoke_bill_endorsement(bill_id: str) -> JSONResponse:
    bill = bills_mod.load_bill(bill_id)
    if bill is None:
        raise HTTPException(status_code=404, detail="Bill not found")
    if not bills_mod.revoke_endorsement(bill, tenant.citizen_id()):
        raise HTTPException(status_code=400, detail="No revocable endorsement (not endorsed, or the 24h window has passed).")
    bills_mod.save_bill(bill)
    audit.log_event("endorsement_revoked", {"id": bill.id})
    return JSONResponse(content={"bill": _bill_out(bill)})


@app.post("/api/bills/{bill_id}/simulate-endorsements")
@_bill_serialized
def simulate_endorsements(bill_id: str, req: SimulateRequest) -> JSONResponse:
    """Demo scaffold: add N simulated endorsements so thresholds are reachable
    with one human. The Proxy Chamber phase replaces this with real Avatars."""
    bill = bills_mod.load_bill(bill_id)
    if bill is None:
        raise HTTPException(status_code=404, detail="Bill not found")
    if bill.state != bills_mod.BillState.ENDORSING:
        raise HTTPException(status_code=400, detail="Bill is not open for endorsement")
    bill.simulated_endorsements += max(0, req.count)
    _freeze_and_analyze(bill)
    bills_mod.save_bill(bill)
    payload = {"bill": _bill_out(bill)}
    llm.absorb_reported_usage(payload)
    return JSONResponse(content=payload)


@app.post("/api/bills/{bill_id}/vote")
@_bill_serialized
def vote_on_bill(bill_id: str) -> JSONResponse:
    """Cast this citizen's Avatar vote on a bill open for voting (issue #21).

    Each citizen's Avatar votes once. In invite mode the bill stays open until
    its voting window ends, then every Avatar vote plus the synthetic
    population is tallied. In local mode the single operator's vote closes the
    bill at once.
    """
    bill = bills_mod.load_bill(bill_id)
    if bill is None:
        raise HTTPException(status_code=404, detail="Bill not found")
    _persist_refresh(bill)
    if bill.state != bills_mod.BillState.VOTING:
        raise HTTPException(status_code=400, detail=f"Bill is not open for voting (state: {bill.state}).")

    citizen = tenant.citizen_id()
    if citizen in bill.avatar_votes:
        raise HTTPException(
            status_code=400,
            detail="Your Avatar has already voted on this bill. The result is tallied when voting closes.",
        )

    profile = profile_mod.load_profile()
    if profile is None:
        raise HTTPException(status_code=400, detail="Configure your Avatar first (visit /avatar).")

    try:
        if bill.analysis is None:
            bill.analysis = comparison.analyze_for_api(bills_mod.frozen_text(bill))
        # This citizen's own Avatar votes through the full engine (values + delegates).
        av = avatar.cast_vote(bill.analysis, profile)
        tags = _ensure_tags(bill)
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    except ValueError as e:
        if _is_model_text_error(e):
            detail = f"Produced unparseable output: {e}"
            status = 502
        else:
            detail = f"Vote failed: {e}"
            status = 500
        raise HTTPException(status_code=status, detail=detail) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Vote failed: {e}") from e

    untagged = chamber.missing_tags(bill.analysis, tags)
    if untagged:
        # The population would abstain on these and the Avatars alone would
        # decide them. Record nothing; the bill stays open for voting.
        bill.section_tags = None
        raise HTTPException(
            status_code=502,
            detail=(
                "The chamber could not tag section(s) "
                + ", ".join(untagged)
                + ". No vote was recorded. Try the vote again."
            ),
        )

    bill.avatar_votes[citizen] = av.to_dict()
    if invites.invite_mode_enabled():
        audit.log_event("avatar_vote_recorded", {
            "id": bill.id, "title": bill.title, "avatar_votes": len(bill.avatar_votes),
            "voting_closes_at": bill.voting_closes_at,
        })
    else:
        _close_voting(bill)
    bills_mod.save_bill(bill)

    payload = {"bill": _bill_out(bill)}
    llm.absorb_reported_usage(payload)
    return JSONResponse(content=payload)


# ── Proxy Chamber: population ─────────────────────────────────────────────────


class RegeneratePopulationRequest(BaseModel):
    size: Optional[int] = None


@app.get("/api/population")
def get_population() -> JSONResponse:
    """Synthetic population: size, archetypes, per-axis means, and compasses."""
    body = population.distribution()
    body["regenerate_allowed"] = not invites.invite_mode_enabled()
    return JSONResponse(content=body)


@app.post("/api/population/regenerate")
def regenerate_population(req: RegeneratePopulationRequest) -> JSONResponse:
    """Replace the synthetic population. Operator only (issue #21).

    In invite mode every tester's chamber votes against this one population,
    so a tester must not be able to swap it out from under the others.
    """
    if invites.invite_mode_enabled():
        raise HTTPException(
            status_code=403,
            detail=(
                "In invite mode the synthetic population is fixed, so every tester "
                "votes against the same chamber. Only the operator can regenerate it."
            ),
        )
    citizens = population.generate_population(req.size)
    audit.log_event("population_generated", {"size": len(citizens)})
    return JSONResponse(content=population.distribution(citizens))


def ensure_port_available(host: str, port: int) -> None:
    """Exit before the startup banner when the bind port is already taken."""
    import errno
    import socket
    import sys

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((host, port))
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            print(
                f"Port {port} on {host} is already in use. "
                "Set PORT to a free port and start again.",
                file=sys.stderr,
            )
            raise SystemExit(1) from exc
        raise
    finally:
        sock.close()


def resolve_bind_host(argv: list[str] | None = None) -> str:
    """Address ``python main.py`` binds.

    ``--host`` wins when it is passed. Otherwise the HOST environment variable
    is used. When neither is set, the default stays ``127.0.0.1`` (localhost).
    ``0.0.0.0`` is opt-in and exposes the app to the local network.
    """
    import argparse

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--host", default=None)
    args, _unknown = parser.parse_known_args([] if argv is None else argv)
    if args.host:
        return args.host
    return os.environ.get("HOST", "127.0.0.1")


def trusted_proxy_setting(raw: str | None) -> str | None:
    """Validate TRUSTED_PROXY_IPS for uvicorn's forwarded_allow_ips.

    Behind a hosting proxy every request comes from the proxy's address, so
    the per-IP limit sees one client and the request scheme reads http even
    on an https site (issues #11 and #12). Uvicorn rewrites the client
    address from X-Forwarded-For and the scheme from X-Forwarded-Proto, but
    only for peers it trusts. This names those peers: comma-separated IP
    addresses or CIDR ranges. None keeps uvicorn's default (127.0.0.1).

    "*" is refused: trusting every peer lets any client claim any address.
    """
    if raw is None or not raw.strip():
        return None
    entries: list[str] = []
    for part in raw.split(","):
        item = part.strip()
        if not item:
            continue
        if item == "*":
            raise ValueError(
                "TRUSTED_PROXY_IPS=* would let any client fake its address. "
                "Name the proxy's addresses or CIDR range instead."
            )
        try:
            network = ipaddress.ip_network(item, strict=False)
        except ValueError as exc:
            raise ValueError(f"TRUSTED_PROXY_IPS entry {item!r} is not an IP address or CIDR range") from exc
        entries.append(str(network) if "/" in item else item)
    return ",".join(entries) or None


def main() -> None:
    """Entry point for `python main.py`."""
    import uvicorn

    global bind_host, bind_port

    port = int(os.environ.get("PORT", "8000"))
    host = resolve_bind_host(sys.argv[1:])
    # Token first, then the port, then the banner. A refused start prints neither
    # the banner nor the listen line. The port check still exits before the banner.
    ensure_access_token(host)
    ensure_port_available(host, port)
    bind_host = host
    bind_port = port

    if not is_loopback_host(host):
        print(format_lan_banner(host, port), file=sys.stderr, flush=True)

    print(f"Starting Bill Summarizer on http://{host}:{port}")
    print(f"LLM provider: {config.LLM_PROVIDER} (primary model {config.MODEL})")
    print(f"API key configured: {llm.credentials_configured()}")

    try:
        trusted = trusted_proxy_setting(os.environ.get("TRUSTED_PROXY_IPS"))
    except ValueError as exc:
        print(f"Refusing to start: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    run_options: dict = {"host": host, "port": port, "log_level": "info", "proxy_headers": True}
    if trusted:
        run_options["forwarded_allow_ips"] = trusted
        print(f"Trusting X-Forwarded-For and X-Forwarded-Proto from: {trusted}")

    uvicorn.run(app, **run_options)


if __name__ == "__main__":
    main()
