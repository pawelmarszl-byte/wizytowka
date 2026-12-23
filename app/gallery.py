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
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit

LOCAL_DIR = Path(__file__).resolve().parent.parent / ".galeria-web"
MAPS_DIR = Path(__file__).resolve().parent / "maps"
INDEX = "index.json"
OLD = "dawniej/"  # sub-folder of an album with historical photos
FILM = "film/"    # sub-folder with films; in the index a film is listed as its poster plus "film": true
COOKIE = "galeria"
STYLES = ("mozaika",)  # looks an album can ask for with "styl"; without one it is cut paper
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
        with urllib.request.urlopen(req, timeout=max(60, len(data) / 50_000) if data else 10) as resp:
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
    caption: str = ""
    taken: datetime | None = None
    credit: str = ""  # historical photos: year, author and licence, shown instead of the time

    @property
    def when(self) -> str:
        if self.credit:
            return self.credit
        return f"{polish_dates([self.taken])}, {self.taken:%H:%M}" if self.taken else ""


@dataclass(frozen=True)
class Fact:
    title: str
    text: str
    scene: str = ""  # a drawn scene to go with it: "najazd", "barszcz", "wieza", "ogniska", "zrodlo", "plyty", "budowa", "kwartal" or "kolumb"
    map: dict | None = None  # a closer look at a region, see region_of()
    photos: tuple[Photo, ...] = ()  # small photos next to the text, instead of a screen of their own
    film: Photo | None = None  # the poster; the film itself is "<key>.mp4"
    source: str = ""  # where it comes from, in small print


@dataclass(frozen=True)
class Chapter:
    title: str
    text: str
    motif: str
    photos: tuple[Photo, ...]
    dates: str = ""
    scenes: tuple[Photo | Fact, ...] = ()  # what the wall shows one at a time: the photos with facts in between


def scenes_of(photos: list[tuple[str, Photo]], extras: list[tuple[str, Photo | Fact]]) -> tuple[Photo | Fact, ...]:
    """Each extra (fact, historical photo) follows the photo it names in "po"; without one, it comes at the start."""
    names = {name for name, _ in photos}
    out: list[Photo | Fact] = [x for after, x in extras if after not in names]
    for name, photo in photos:
        out.append(photo)
        out += [x for after, x in extras if after == name]
    return tuple(out)


@dataclass(frozen=True)
class Album:
    slug: str
    title: str
    photos: tuple[Photo, ...]
    chapters: tuple[Chapter, ...] = ()
    intro: str = ""
    dates: str = ""
    map: dict | None = None
    cover: Photo | None = None
    style: str = ""


MONTHS = ("stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
          "października", "listopada", "grudnia")


def polish_dates(days: list) -> str:
    """"23 sierpnia", "25–27 sierpnia" or "23 sierpnia – 4 września"."""
    days = [d for d in days if d]
    if not days:
        return ""
    a, b = min(days), max(days)
    last = f"{b.day} {MONTHS[b.month - 1]}"
    if a.date() == b.date():
        return last
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day}–{last}"
    return f"{a.day} {MONTHS[a.month - 1]} – {last}"


def _offset(text: str) -> timedelta | None:
    m = re.fullmatch(r"([+-])(\d\d):(\d\d)", text or "")
    return (1 if m[1] == "+" else -1) * timedelta(hours=int(m[2]), minutes=int(m[3])) if m else None


def local_time(photo: dict, zone: str) -> datetime | None:
    """When a photo was taken, on a local clock: corrects a camera still set to the time at home."""
    try:
        taken = datetime.strptime(photo["taken"], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None
    camera, local = _offset(photo.get("offset", "")), _offset(zone)
    return taken + (local - camera) if camera is not None and local is not None else taken


def curve(points: list[tuple[float, float]]) -> str:
    """Smooth SVG path through the points (Catmull-Rom as Bezier curves)."""
    p = [points[0], *points, points[-1]]
    d = f"M{points[0][0]:.0f} {points[0][1]:.0f}"
    for a, b, c, e in zip(p, p[1:], p[2:], p[3:]):
        d += (f"C{b[0] + (c[0] - a[0]) / 6:.0f} {b[1] + (c[1] - a[1]) / 6:.0f} "
              f"{c[0] - (e[0] - b[0]) / 6:.0f} {c[1] - (e[1] - b[1]) / 6:.0f} {c[0]:.0f} {c[1]:.0f}")
    return d


def read_map(name) -> dict | None:
    path = MAPS_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if re.fullmatch(r"[a-z0-9-]+", str(name)) and path.is_file() else None


def region_of(name, country_name) -> dict | None:
    """A relief map of one region, and where it lies on the country's map so that the page can zoom from one to the other."""
    r, m = read_map(name), read_map(country_name)
    if not (r and m and "layers" in r):
        return None
    # country -> region coordinates: p * (sx, sy) + (tx, ty)
    sx, sy = r["kx"] / m["kx"], r["ky"] / m["ky"]
    tx, ty = (m["lon"] - r["lon"]) * r["kx"] - m["pad"] * sx, (r["lat"] - m["lat"]) * r["ky"] - m["pad"] * sy
    # seen from far away the country is as wide as the frame; zooming is then plain scaling around one fixed point
    far = r["width"] / m["width"] / sx
    fixed = [-t * far + shift for t, shift in ((tx, 0), (ty, (r["height"] - m["height"] * sy * far) / 2))]
    x, y = (v / (1 - far) for v in fixed)
    return r | {"country": m["path"], "far": {"scale": round(far, 5), "x": round(x, 1), "y": round(y, 1),
                "transform": f"matrix({sx:.4f} 0 0 {sy:.4f} {tx:.1f} {ty:.1f})"}}


def map_of(story: dict) -> dict | None:
    """The outline from app/maps/ with the stops and the legs between them; the first point is where the trip starts."""
    m, start = read_map(story.get("mapa")), story.get("start")
    if not (m and start):
        return None

    def xy(point) -> tuple[float, float]:
        if "matrix" in m:  # a turned map: x = a * lon + b * lat + c, y = d * lon + e * lat + f
            a, b, c, d, e, f = m["matrix"]
            return a * point[1] + b * point[0] + c, d * point[1] + e * point[0] + f
        return m["pad"] + (point[1] - m["lon"]) * m["kx"], m["pad"] + (m["lat"] - point[0]) * m["ky"]

    stops, legs = [], []
    for s in (start, *story["przystanki"]):
        x, y = xy(s["punkt"])
        if stops:
            before = (start, *story["przystanki"])[len(stops) - 1]
            legs.append(curve([xy(q) for q in (before["punkt"], *s.get("przez", ()), s["punkt"])]))
        dx, dy, anchor = s.get("etykieta", (14, 8, "start"))
        stops.append({"name": s["nazwa"], "x": round(x), "y": round(y), "dx": dx, "dy": dy, "anchor": anchor,
                      "minor": bool(s.get("drobna")), "back": bool(stops) and list(s["punkt"]) == list(start["punkt"])})
    return {"width": m["width"], "height": m["height"], "path": m["path"], "stops": stops, "legs": legs,
            **{k: m[k] for k in ("parks", "streets", "roads") if k in m}}


def read_index(store) -> dict:
    """{album slug: {"title", "folder", "story"?, "photos": {file name: {"key", "w", "h", "taken", "offset"}}}}"""
    raw = store.get(INDEX)
    return json.loads(raw) if raw else {}


def album_from(slug: str, a: dict) -> Album:
    """An album is one chapter, or a story in chapters when its folder has an opis.json (see tools/galeria.py)."""
    story = a.get("story") or {}
    captions, stops = story.get("podpisy", {}), story.get("przystanki", [])
    photos, old, films = [], {}, {}
    for name, p in a["photos"].items():
        stem = name.rsplit(".", 1)[0]
        if stem.startswith(OLD):
            old[stem.removeprefix(OLD)] = p
            continue
        if stem.startswith(FILM):
            films[stem.removeprefix(FILM)] = Photo(p["key"], p["w"], p["h"])
            continue
        photos.append((stem, Photo(p["key"], p["w"], p["h"], captions.get(stem, ""), local_time(p, story.get("strefa", "")))))
    photos.sort(key=lambda sp: (sp[1].taken or datetime.max, sp[1].key))

    named = dict(photos)
    beside = {n for s in stops for f in s.get("ciekawostki", ()) for n in f.get("zdjecia", ())}

    def extras_of(stop: dict) -> list[tuple[str, Photo | Fact]]:
        out = [(o.get("po", ""), Photo(p["key"], p["w"], p["h"], o["podpis"], None, o["kredyt"]))
               for o in stop.get("dawniej", ()) if (p := old.get(o["plik"]))]
        return out + [(f.get("po", ""), Fact(f["haslo"], f["tekst"], f.get("scena", ""),
                                             region_of(f["mapa"], story.get("mapa")) if "mapa" in f else None,
                                             tuple(named[n] for n in f.get("zdjecia", ()) if n in named), films.get(f.get("film")), f.get("zrodla", "")))
                      for f in stop.get("ciekawostki", ()) if "film" not in f or f["film"] in films]

    groups: list[list[tuple[str, Photo]]] = [[] for _ in stops] or [photos]
    if stops:
        for stem, p in photos:  # a photo belongs to the last stop that had begun by then
            day = f"{p.taken:%Y-%m-%d %H:%M}" if p.taken else "9999"  # "od" is a day, or a day and time
            groups[max((i for i, s in enumerate(stops) if s["od"] <= day), default=0)].append((stem, p))
    chapters = tuple(Chapter(s.get("nazwa", ""), s.get("tekst", ""), s.get("motyw", "las"), tuple(p for _, p in g),
                             polish_dates([p.taken for _, p in g]) if stops else "", scenes_of([sp for sp in g if sp[0] not in beside], extras_of(s)))
                     for s, g in zip(stops or [{}], groups))
    return Album(slug, a["title"], tuple(p for c in chapters for p in c.photos), chapters, story.get("wstep", ""),
                 polish_dates([p.taken for _, p in photos]) if stops else "", map_of(story) if stops else None,
                 named.get(story.get("okladka")) or (photos[0][1] if photos else None),
                 story["styl"] if story.get("styl") in STYLES else "")


def albums_from(index: dict) -> list[Album]:
    """Newest folder first ("2026-08 Gruzja" before "2025-02 Francja"); photos in the order they were taken."""
    return [album_from(slug, a) for slug, a in sorted(index.items(), key=lambda kv: kv[1]["folder"], reverse=True)
            if any(not name.startswith((OLD, FILM)) for name in a["photos"])]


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

    def film_url(self, poster: Photo) -> str:
        return self.store.url(f"{poster.key}.mp4")

    def local_file(self, key: str) -> Path | None:
        """Path of a photo or film served from disk; only files the index knows about."""
        if not isinstance(self.store, LocalStore):
            return None
        for a in self.albums():
            scenes = [s for c in a.chapters for s in c.scenes]
            films = [s.film for s in scenes if isinstance(s, Fact) and s.film]
            photos = (*a.photos, *films, *(s for s in scenes if isinstance(s, Photo)))
            if any(key in (f"{p.key}-s.webp", f"{p.key}-l.webp") for p in photos) or any(key == f"{p.key}.mp4" for p in films):
                return self.store.root / key
        return None
