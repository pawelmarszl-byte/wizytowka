"""Put the photos from Galeria/<album>/ on the /galeria page.

    .venv/Scripts/python tools/galeria.py            add new and changed photos
    .venv/Scripts/python tools/galeria.py --usun     also take down photos that are no longer in Galeria/

Every folder in Galeria/ is an album; a leading date ("2026-08 Gruzja") sets the order and is not shown. Each photo
gets two uncropped WebP copies without metadata (so without GPS position): long edge 900 and 2000 px. The copies are
kept in .galeria-web/ and, when .env holds the R2_* keys, uploaded to the R2 bucket. Originals stay on this computer.

An optional opis.json in the album folder turns the album into a story with a map: "wstep", "okladka" (cover photo), "styl" ("mozaika" = broken tiles instead of cut paper), "strefa" (local time, e.g.
"+04:00"), "mapa" (a file in app/maps/), "start" and "przystanki" (stops: "nazwa", "od" = first day, or day and time "2026-11-06 14:00", "tekst", "motyw",
"punkt" = [lat, lon], optional "przez" = points on the way "etykieta" = label offset,
"drobna" = no label on a phone, "ciekawostki" = facts: "haslo", "tekst", "po" = photo it comes after,
"scena": "najazd" (raid), "barszcz" (hogweed), "wieza" (a tower cut open), "ogniska" (signal fires, needs "mapa"), "zrodlo" (why a spring turns to rust), "plyty" (Arabia runs into Eurasia),
"budowa" (the Sagrada Família year by year), "kwartal" (a block of the Eixample) or "kolumb" (where Columbus points) = with that picture; the last three need "styl", "mapa" = zoom in on a regional map from app/maps/,
"zdjecia" = photos shown small beside the text, "film" = a film from the sub-folder film/ on a screen of its own, "zrodla" = sources in small print;
"dawniej" = historical photos from the sub-folder dawniej/: "plik" without the extension, "podpis", "kredyt", "po"), "podpisy" (file name without
the extension -> caption). It is uploaded with the album list, never committed.

A film is two files with the same name in the sub-folder film/: name.mp4 (H.264, uploaded as it is) and name.jpg, its poster.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import urllib.error
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.gallery import FILM, INDEX, OLD, LocalStore, album_from, r2_from_env, read_index  # noqa: E402
from app.offclock import web_name  # noqa: E402

ORIGINALS = ROOT / "Galeria"
STORY = "opis.json"
SIZES = (("s", 900, 78), ("l", 2000, 80))
SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


def load_env(path: Path = ROOT / ".env") -> None:
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def slug_of(name: str) -> str:
    return web_name(name + ".x") or hashlib.sha256(name.encode()).hexdigest()[:8]


def title_of(folder: str) -> str:
    return re.sub(r"^\d{4}([-._]\d{2}){0,2}[\s_-]+", "", folder).strip() or folder


def save_index(store, index: dict) -> None:
    store.put(INDEX, json.dumps(index, ensure_ascii=False, indent=1).encode(), "application/json")


def files_of(photo: dict) -> list[str]:
    return [f"{photo['key']}-{tag}.webp" for tag, _, _ in SIZES] + ([f"{photo['key']}.mp4"] if photo.get("film") else [])


def clock(im: Image.Image) -> dict:
    """When the photo was taken and the time zone the camera was set to."""
    exif = im.getexif()
    details = exif.get_ifd(0x8769)
    return {"taken": str(details.get(0x9003) or exif.get(0x0132) or ""), "offset": str(details.get(0x9011) or details.get(0x9010) or "")}


def read_story(folder: Path, album: dict, old: dict | None) -> dict | None:
    """The folder's opis.json, checked by building the album from it; a broken one leaves the published story alone."""
    path = folder / STORY
    if not path.is_file():
        return None
    try:
        story = json.loads(path.read_text(encoding="utf-8-sig"))
        album_from("test", {**album, "story": story})
        return story
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as err:
        print(f"!! {folder.name}/{STORY}: błąd w opisie, zostaje poprzedni ({type(err).__name__}: {err})")
        return old


def convert(original: Path, key: str, local: LocalStore) -> dict:
    with Image.open(original) as im:
        when = clock(im)
        im = ImageOps.exif_transpose(im).convert("RGB")
        size = im.size
        for tag, edge, quality in SIZES:
            copy = im.copy()
            copy.thumbnail((edge, edge), Image.LANCZOS)
            buf = io.BytesIO()
            copy.save(buf, "WEBP", quality=quality, method=6)
            local.put(f"{key}-{tag}.webp", buf.getvalue(), "image/webp")
            size = copy.size
    return {"key": key, "w": size[0], "h": size[1], **when}


def scan(originals: Path, local: LocalStore) -> dict:
    """Index of what is in Galeria/ right now, making the web copies that are missing."""
    old, index = read_index(local), {}
    for folder in sorted(p for p in originals.iterdir() if p.is_dir() and not p.name.startswith(".")):
        slug = slug_of(folder.name)
        if slug in index:
            print(f"!! {folder.name}: taki sam adres jak inny album, pomijam (zmień nazwę folderu)")
            continue
        known, photos = old.get(slug, {}).get("photos", {}), {}
        files = [f for sub in (folder, folder / OLD, folder / FILM) if sub.is_dir() for f in sub.iterdir()]
        for f in sorted(p for p in files if p.is_file()):
            name = f.relative_to(folder).as_posix()  # "DSCF1.jpg" or "dawniej/omalo.jpg"
            if f.name == STORY:
                continue
            film = f.with_suffix(".mp4") if name.startswith(FILM) else None
            if film and f.suffix.lower() == ".mp4":
                if not any(f.with_suffix(s).is_file() for s in SUFFIXES):
                    print(f"!! {folder.name}/{name}: brak okładki {f.stem}.jpg, pomijam")
                continue
            if film and not film.is_file():
                print(f"!! {folder.name}/{name}: brak filmu {film.name}, pomijam")
                continue
            if f.suffix.lower() not in SUFFIXES:
                print(f"!! {folder.name}/{f.name}: nieobsługiwany format, pomijam (zapisz jako JPG)")
                continue
            stat = f.stat()
            about = f"{f.name}|{stat.st_size}|{int(stat.st_mtime)}"
            if film:
                about += f"|{film.stat().st_size}|{int(film.stat().st_mtime)}"
            version = hashlib.sha256(about.encode()).hexdigest()[:10]
            key = f"{slug}/{web_name(f.name)}-{version}"
            photo = known.get(name)
            if not (photo and photo["key"] == key and all((local.root / n).is_file() for n in files_of(photo))):
                try:
                    photo = convert(f, key, local)
                    if film:
                        local.put(f"{key}.mp4", film.read_bytes(), "video/mp4")
                        photo["film"] = True
                except OSError as err:
                    print(f"!! {folder.name}/{f.name}: nie da się otworzyć, pomijam ({err})")
                    # keep the version already shown, if any
                    if name in known:
                        photos[name] = known[name]
                    continue
                print(f"+  {folder.name}/{f.name}")
            if "offset" not in photo:  # made before the time zone was kept
                with Image.open(f) as im:
                    photo = {**photo, **clock(im)}
            photos[name] = photo
        index[slug] = {"title": title_of(folder.name), "folder": folder.name, "photos": photos}
        story = read_story(folder, index[slug], old.get(slug, {}).get("story"))
        if story:
            index[slug]["story"] = story
    return index


def publish(current: dict, store, source: LocalStore, remove: bool) -> tuple[int, int, int]:
    """Bring a store in line with `current`. Photos gone from the disk stay up unless `remove`.

    Order matters: photos first, then the index, then the old files, so the page never points at a missing photo.
    Returns (photos added, photos removed, photos kept although they are gone from the disk).
    """
    before = read_index(store)
    after = {slug: {**a, "photos": dict(a["photos"])} for slug, a in current.items()}
    kept = 0
    if not remove:
        for slug, a in before.items():
            target = after.setdefault(slug, {**a, "photos": {}})["photos"]
            for name, photo in a["photos"].items():
                if name not in target:
                    target[name] = photo
                    kept += 1
    keys = lambda index: {p["key"]: p for a in index.values() for p in a["photos"].values()}  # noqa: E731
    old, new = keys(before), keys(after)
    added = [p for k, p in new.items() if k not in old]
    if store is not source:
        for i, photo in enumerate(added, 1):
            for name in files_of(photo):
                store.put(name, source.get(name), "video/mp4" if name.endswith(".mp4") else "image/webp")
            print(f"\rWysyłanie: {i}/{len(added)}", end="\n" if i == len(added) else "", flush=True)
    if after != before:
        save_index(store, after)
    gone = [p for k, p in old.items() if k not in new]
    for photo in gone:
        for name in files_of(photo):
            store.delete(name)
    return len(added), len(gone), kept


def main(remove: bool = False) -> int:
    load_env()
    ORIGINALS.mkdir(exist_ok=True)
    local = LocalStore()
    current = scan(ORIGINALS, local)
    if not any(a["photos"] for a in current.values()):
        print("Galeria/ jest pusta. Załóż w niej folder na album, np. Galeria/2026-08 Gruzja/, i wrzuć zdjęcia.")
        return 1
    result = publish(current, local, local, remove)
    where, r2 = "lokalnie (brak kluczy R2 w .env)", r2_from_env()
    if r2:
        try:
            result = publish(current, r2, local, remove)
        except urllib.error.HTTPError as err:
            print(f"\nR2 odmówiło: {err.code} {err.reason}. Sprawdź klucze w .env i czy token ma prawo zapisu.")
            return 1
        except OSError as err:
            print(f"\nBrak połączenia z R2: {err}. Uruchom ponownie, nic nie zginęło.")
            return 1
        where = "w R2"
    added, gone, kept = result
    print(f"Gotowe {where}: dodane {added}, usunięte {gone}.")
    if kept:
        print(f"{kept} zdjęć nie ma już na dysku, ale zostały w galerii. Żeby je zdjąć: tools/galeria.py --usun")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main("--usun" in sys.argv[1:]))
