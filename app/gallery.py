"""/galeria: photo albums behind a simple shared login.

The photos never enter this repo. tools/galeria.py makes web copies from the originals in Galeria/<album>/ and puts
them in a private Cloudflare R2 bucket next to an index.json that describes the albums. The page reads that index and
hands out short-lived signed links, so browsers fetch the photos straight from R2. Without the R2_* variables
(local work, tests) the same files are read from .galeria-web/ on disk.

The default login is public on purpose (it only keeps passers-by out), which is why the site itself can't upload or
delete anything. GALLERY_USER / GALLERY_PASSWORD override it without touching the code.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit

LOCAL_DIR = Path(__file__).resolve().parent.parent / ".galeria-web"
INDEX = "index.json"
COOKIE = "galeria"
INDEX_TTL = 60          # seconds the album list is kept in memory
LINK_WINDOW = 6 * 3600  # links stay identical for this long, so the browser can cache the photos


# ------------------------------------------------------------------------- login


def _credentials() -> tuple[str, str]:
    return os.environ.get("GALLERY_USER") or "admin", os.environ.get("GALLERY_PASSWORD") or "admin"


def login_token() -> str:
    """Cookie value of a logged-in visitor; changing the password logs everybody out."""
    return hashlib.sha256("\0".join(("galeria", *_credentials())).encode()).hexdigest()


def check_login(user: str, password: str) -> bool:
    good_user, good_password = _credentials()
    return hmac.compare_digest(user.strip().encode(), good_user.encode()) & \
        hmac.compare_digest(password.encode(), good_password.encode())


def is_logged_in(cookie: str | None) -> bool:
    return hmac.compare_digest((cookie or "").encode(), login_token().encode())


# ------------------------------------------------------------------------- storage


def presign(method: str, host: str, path: str, key_id: str, secret: str, when: datetime, expires: int,
            region: str = "auto") -> str:
    """Signed URL for an S3-compatible store (AWS Signature Version 4, query-string form)."""
    stamp, day = when.strftime("%Y%m%dT%H%M%SZ"), when.strftime("%Y%m%d")
    scope = f"{day}/{region}/s3/aws4_request"
    path = quote(path, safe="/-_.~")
    query = "&".join(f"{k}={quote(v, safe='-_.~')}" for k, v in (
        ("X-Amz-Algorithm", "AWS4-HMAC-SHA256"), ("X-Amz-Credential", f"{key_id}/{scope}"), ("X-Amz-Date", stamp),
        ("X-Amz-Expires", str(expires)), ("X-Amz-SignedHeaders", "host")))
    request = "\n".join((method, path, query, f"host:{host}", "", "host", "UNSIGNED-PAYLOAD"))
    to_sign = "\n".join(("AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(request.encode()).hexdigest()))
    key = f"AWS4{secret}".encode()
    for part in (day, region, "s3", "aws4_request"):
        key = hmac.new(key, part.encode(), hashlib.sha256).digest()
    return f"https://{host}{path}?{query}&X-Amz-Signature={hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()}"


class LocalStore:
    def __init__(self, root: Path = LOCAL_DIR):
        self.root = root

    def get(self, key: str) -> bytes | None:
        path = self.root / key
        return path.read_bytes() if path.is_file() else None

    def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def delete(self, key: str) -> None:
        (self.root / key).unlink(missing_ok=True)

    def url(self, key: str) -> str:
        return f"/galeria/foto/{key}"


class R2Store:
    def __init__(self, endpoint: str, bucket: str, key_id: str, secret: str):
        self.host = urlsplit(endpoint if "//" in endpoint else f"https://{endpoint}").netloc
        self.bucket, self.key_id, self.secret = bucket, key_id, secret

    def _sign(self, method: str, key: str, when: datetime, expires: int) -> str:
        return presign(method, self.host, f"/{self.bucket}/{key}", self.key_id, self.secret, when, expires)

    def _call(self, method: str, key: str, data: bytes | None = None, headers: dict | None = None) -> bytes:
        url = self._sign(method, key, datetime.now(timezone.utc), 300)
        req = urllib.request.Request(url, data=data, method=method, headers={"User-Agent": "galeria", **(headers or {})})
        with urllib.request.urlopen(req, timeout=60 if data else 10) as resp:
            return resp.read()

    def get(self, key: str) -> bytes | None:
        try:
            return self._call("GET", key)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None
            raise

    def put(self, key: str, data: bytes, content_type: str) -> None:
        cache = "no-cache" if key == INDEX else "private, max-age=31536000, immutable"
        self._call("PUT", key, data, {"Content-Type": content_type, "Cache-Control": cache})

    def delete(self, key: str) -> None:
        self._call("DELETE", key)

    def url(self, key: str) -> str:
        start = int(time.time()) // LINK_WINDOW * LINK_WINDOW
        return self._sign("GET", key, datetime.fromtimestamp(start, timezone.utc), 2 * LINK_WINDOW)


def r2_from_env() -> R2Store | None:
    values = [(os.environ.get(k) or "").strip()
              for k in ("R2_ENDPOINT", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY")]
    return R2Store(*values) if all(values) else None


# ------------------------------------------------------------------------- albums


@dataclass(frozen=True)
class Photo:
    key: str  # "<album>/<name>-<version>", without the "-s.webp" / "-l.webp" ending
    w: int
    h: int


@dataclass(frozen=True)
class Album:
    slug: str
    title: str
    photos: tuple[Photo, ...]


def read_index(store) -> dict:
    """{album slug: {"title", "folder", "photos": {original file name: {"key", "w", "h", "taken"}}}}"""
    raw = store.get(INDEX)
    return json.loads(raw) if raw else {}


def albums_from(index: dict) -> list[Album]:
    """Newest folder first ("2026-08 Gruzja" before "2025-02 Francja"); photos in the order they were taken."""
    out = []
    for slug, a in sorted(index.items(), key=lambda kv: kv[1]["folder"], reverse=True):
        photos = sorted(a["photos"].items(), key=lambda kv: (kv[1]["taken"], kv[0]))
        if photos:
            out.append(Album(slug, a["title"], tuple(Photo(p["key"], p["w"], p["h"]) for _, p in photos)))
    return out


class Gallery:
    def __init__(self, store=None):
        self.store = store or r2_from_env() or LocalStore()
        self._albums: list[Album] = []
        self._read_at: float | None = None

    def albums(self) -> list[Album]:
        """The album list; if R2 is unreachable the last known list is used, and OSError raised when there is none."""
        if self._read_at is None or time.monotonic() - self._read_at > INDEX_TTL:
            try:
                self._albums = albums_from(read_index(self.store))
            except OSError:
                if self._read_at is None:
                    raise
            self._read_at = time.monotonic()
        return self._albums

    def album(self, slug: str) -> Album | None:
        return next((a for a in self.albums() if a.slug == slug), None)

    def url(self, photo: Photo, size: str) -> str:
        return self.store.url(f"{photo.key}-{size}.webp")

    def local_file(self, key: str) -> Path | None:
        """Path of a photo served from disk; only files the index knows about."""
        if isinstance(self.store, LocalStore) and any(
                key in (f"{p.key}-s.webp", f"{p.key}-l.webp") for a in self.albums() for p in a.photos):
            return self.store.root / key
        return None
