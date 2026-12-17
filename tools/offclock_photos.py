"""Make the web copies for the Off the clock page from the originals in Zdjecia/.

Every trip in app/offclock.py names its folder of originals (`source`, e.g. "2026-08 Gruzja") and its web folder
(`folder`, e.g. "georgia"). For each original that has no web copy yet, this writes two WebP files without metadata:
<name>-s.webp (long edge 900 px, q78) and <name>-l.webp (long edge 2000 px, q80), where <name> is the file name in
lower case with spaces and underscores turned into dashes ("Gruzja_lodowiec.JPG" -> "gruzja-lodowiec").
Nothing is cropped. Copies that already exist are left alone; pass --force to redo them. Copies whose original is
no longer in the folder are deleted, so the folder in Zdjecia/ decides what is on the page (sub-folders are ignored:
moving a photo into one takes it off the page and keeps the original).

    .venv/Scripts/python tools/offclock_photos.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.offclock import PHOTO_DIR, TRIPS, web_name  # noqa: E402

ORIGINALS = ROOT / "Zdjecia"
SIZES = (("s", 900, 78), ("l", 2000, 80))


def main(force: bool = False) -> None:
    made = 0
    for trip in TRIPS:
        src = ORIGINALS / trip.source
        if not src.is_dir():
            print(f"!! no folder {src}")
            continue
        out = PHOTO_DIR / trip.folder
        out.mkdir(parents=True, exist_ok=True)
        originals = [f for f in sorted(src.iterdir()) if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png")]
        keep = {web_name(f.name) for f in originals}
        for old in sorted(out.glob("*.webp")):
            if old.name[:-7] not in keep:
                old.unlink()
                print(f"-  {trip.folder}/{old.name}")
        for f in originals:
            name = web_name(f.name)
            todo = [(tag, edge, q) for tag, edge, q in SIZES if force or not (out / f"{name}-{tag}.webp").is_file()]
            if not todo:
                continue
            with Image.open(f) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                for tag, edge, q in todo:
                    copy = im.copy()
                    copy.thumbnail((edge, edge), Image.LANCZOS)
                    copy.save(out / f"{name}-{tag}.webp", "WEBP", quality=q, method=6)
            made += 1
            print(f"+  {trip.folder}/{name}")
    print(f"{made} photo(s) written")


if __name__ == "__main__":
    main(force="--force" in sys.argv)
