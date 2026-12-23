import json
import os
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

os.environ["LEDGERLY_FAST"] = "1"

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app import main  # noqa: E402
from app.gallery import album_from, Gallery, LocalStore, R2Store, albums_from, local_time, polish_dates, presign, read_index  # noqa: E402
from tools import galeria  # noqa: E402


class GalleryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.originals, web = Path(tmp.name) / "Galeria", Path(tmp.name) / "web"
        self.remote = LocalStore(Path(tmp.name) / "remote")
        for folder, name in (("2026-08 Gruzja", "Łódź 1.JPG"), ("2026-08 Gruzja", "b.jpg"), ("2025-02 Francja", "a.jpg")):
            (self.originals / folder).mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (1200, 800), "teal").save(self.originals / folder / name, "JPEG")
        self.local = LocalStore(web)
        self.sync()
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("GALLERY_USER", None)
        os.environ.pop("GALLERY_PASSWORD", None)
        patch = mock.patch.object(main, "gallery", Gallery(self.local))
        patch.start()
        self.addCleanup(patch.stop)
        self.c = TestClient(main.app)

    def sync(self, remove=False):
        with mock.patch("builtins.print"):
            current = galeria.scan(self.originals, self.local)
            galeria.publish(current, self.local, self.local, remove)
            return galeria.publish(current, self.remote, self.local, remove)

    def login(self, password="admin", album=""):
        return self.c.post("/galeria/login", data={"user": "admin", "password": password, "album": album},
                           follow_redirects=False)

    def photo_url(self):
        return self.local.url(next(iter(read_index(self.local)["2026-08-gruzja"]["photos"].values()))["key"] + "-s.webp")

    def test_nothing_shows_without_login(self):
        for url in ("/galeria", "/galeria/2026-08-gruzja", "/galeria/nope"):
            r = self.c.get(url)
            self.assertEqual(r.status_code, 401)
            self.assertNotIn("Gruzja", r.text)
            self.assertIn("noindex", r.headers["x-robots-tag"])
        self.assertEqual(self.c.get(self.photo_url()).status_code, 404)
        self.assertEqual(self.login("wrong").status_code, 401)
        self.assertNotIn("galeria", self.c.get("/sitemap.xml").text)

    def test_albums_and_photos_after_login(self):
        self.assertEqual(self.login(album="2026-08-gruzja").headers["location"], "/galeria/2026-08-gruzja")
        self.assertEqual(self.login(album="//evil.example").headers["location"], "/galeria")
        page = self.c.get("/galeria").text
        self.assertLess(page.index("Gruzja"), page.index("Francja"))
        self.assertNotIn("<strong>2026", page)
        self.assertIn("2 zdjęcia", page)
        self.assertEqual(self.c.get("/galeria/2026-08-gruzja").text.count("data-photo"), 2)
        self.assertEqual(self.c.get(self.photo_url()).headers["content-type"], "image/webp")
        self.assertEqual(self.c.get("/galeria/foto/index.json").status_code, 404)
        self.assertEqual(self.c.get("/galeria/nope").status_code, 404)
        self.c.post("/galeria/wyloguj")
        self.assertEqual(self.c.get("/galeria").status_code, 401)

    def test_password_can_be_changed_without_code(self):
        self.login()
        os.environ["GALLERY_PASSWORD"] = "żółw"
        self.assertEqual(self.c.get("/galeria").status_code, 401)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.login("żółw").status_code, 303)

    STORY = {"wstep": "Dwa tygodnie.", "strefa": "+04:00", "mapa": "gruzja", "start": {"nazwa": "Kutaisi", "punkt": [42.27, 42.7]},
             "przystanki": [{"nazwa": "Mestia", "od": "2026-08-23", "tekst": "Wieża.", "motyw": "wieza", "punkt": [43.04, 42.73],
                             "dawniej": [{"plik": "wieze", "po": "Łódź 1", "podpis": "Kiedyś", "kredyt": "1890, fot. Sella"}]},
                            {"nazwa": "Kazbek", "od": "2026-09-03", "tekst": "Chmury.", "punkt": [42.7, 44.52],
                             "ciekawostki": [{"po": "b", "haslo": "5054 m", "tekst": "Wulkan.", "scena": "najazd"}, {"haslo": "Na start", "tekst": "x", "mapa": "tuszetia"}]}],
             "okladka": "b", "podpisy": {"b": "Szczyt <w chmurach>"}}

    def test_story_with_a_map(self):
        folder = self.originals / "2026-08 Gruzja"
        for name, taken in (("Łódź 1.JPG", "2026:08:23 23:30:00"), ("b.jpg", "2026:09:03 12:00:00")):
            exif = Image.Exif()
            exif.get_ifd(0x8769).update({0x9003: taken, 0x9010: "+02:00"})
            Image.new("RGB", (1201, 800), "teal").save(folder / name, "JPEG", exif=exif)
        (folder / "dawniej").mkdir()
        Image.new("L", (900, 700)).save(folder / "dawniej" / "wieze.jpg", "JPEG")
        (folder / "opis.json").write_text(json.dumps(self.STORY), encoding="utf-8")
        self.sync()
        album = albums_from(read_index(self.remote))[0]
        self.assertEqual([(c.title, c.dates, len(c.photos)) for c in album.chapters],
                         [("Mestia", "24 sierpnia", 1), ("Kazbek", "3 września", 1)])  # 23:30 at home is the 24th there
        self.assertEqual(album.chapters[1].photos[0].when, "3 września, 14:00")
        self.assertEqual([getattr(s, "title", "photo") for s in album.chapters[1].scenes], ["Na start", "photo", "5054 m"])
        old = album.chapters[0].scenes[1]
        self.assertEqual((old.when, len(album.photos)), ("1890, fot. Sella", 2))  # shown, but not one of the trip's photos
        self.assertEqual(album.cover, album.chapters[1].photos[0])
        beside = json.loads(json.dumps(self.STORY))
        beside["przystanki"][1]["ciekawostki"][1] = {"haslo": "Na start", "tekst": "x", "zdjecia": ["b"]}
        moved = album_from("x", {**read_index(self.remote)["2026-08-gruzja"], "story": beside})
        self.assertEqual([len(getattr(s, "photos", "photo")) for s in moved.chapters[1].scenes], [0, 1])  # beside the text, no own screen
        self.assertEqual(len(moved.photos), 2)
        beside["przystanki"][1]["ciekawostki"][0]["scena"] = "barszcz"
        beside["przystanki"][1]["ciekawostki"] += [{"haslo": "Ognie", "tekst": "x", "scena": "ogniska", "mapa": "tuszetia"}, {"haslo": "Piętra", "tekst": "x", "scena": "wieza"},
                                                         {"haslo": "Rdza", "tekst": "x", "scena": "zrodlo", "zrodla": "Novák <2026>"},
                                                         {"haslo": "Arabia", "tekst": "x", "scena": "plyty"}]
        (folder / "opis.json").write_text(json.dumps(beside), encoding="utf-8")
        self.sync()
        with mock.patch.object(main, "gallery", Gallery(self.local)):
            self.login()
            page = self.c.get("/galeria/2026-08-gruzja").text
            self.assertTrue('class="snaps"' in page and 'class="hiker"' in page and "raid-stage" in page and "tower-cut" in page and "spring-cut" in page and 'class="arabia"' in page)
            self.assertIn("<small>Novák &lt;2026&gt;</small>", page)
            self.assertEqual((page.count('class="ember"'), page.count('class="ray"'), page.count("data-zoom")), (19, 18, 0))
            self.assertEqual(self.c.get(self.local.url(f"{moved.cover.key}-s.webp")).status_code, 200)
        (folder / "opis.json").write_text(json.dumps(self.STORY), encoding="utf-8")
        self.sync()
        self.login()
        self.assertEqual(self.c.get(self.local.url(f"{old.key}-l.webp")).status_code, 200)
        page = self.c.get("/galeria/2026-08-gruzja").text
        self.assertEqual((page.count("data-zoom"), page.count("Przełęcz Abano 2826 m</text>")), (1, 1))
        self.assertEqual(page.count('class="geo-done"'), 8)  # two legs, on the opening, two stops and the small map
        self.assertIn("raid-stage", page)
        self.assertIn("Szczyt &lt;w chmurach&gt;", page)
        self.assertNotIn("Szczyt <w", page)
        (folder / "opis.json").write_text('{"przystanki": [{}]}', encoding="utf-8")  # a typo keeps the published story
        self.sync()
        self.assertEqual(albums_from(read_index(self.remote))[0].intro, "Dwa tygodnie.")

    def test_story_in_tiles(self):
        folder = self.originals / "2025-02 Francja"
        for name, taken in (("a.jpg", "2025:02:01 10:00:00"), ("c.jpg", "2025:02:01 18:00:00")):
            exif = Image.Exif()
            exif.get_ifd(0x8769).update({0x9003: taken, 0x9010: "+01:00"})
            Image.new("RGB", (1202, 800), "teal").save(folder / name, "JPEG", exif=exif)
        fact = {"tekst": "x"}
        story = {"styl": "mozaika", "strefa": "+01:00", "mapa": "barcelona", "start": {"nazwa": "Start", "punkt": [41.387, 2.170]}, "przystanki": [
            {"nazwa": "Rano", "od": "2025-02-01", "motyw": "sagrada", "punkt": [41.4036, 2.1744], "ciekawostki": [{"haslo": "Budowa", "scena": "budowa", **fact}]},
            {"nazwa": "Wieczór", "od": "2025-02-01 17:00", "motyw": "port", "punkt": [41.3758, 2.1779],
             "ciekawostki": [{"haslo": "Kwartał", "scena": "kwartal", **fact}, {"haslo": "Kolumb", "scena": "kolumb", **fact}]}]}
        (folder / "opis.json").write_text(json.dumps(story), encoding="utf-8")
        self.sync()
        album = album_from("x", read_index(self.remote)["2025-02-francja"])
        self.assertEqual([(c.title, len(c.photos)) for c in album.chapters], [("Rano", 1), ("Wieczór", 1)])  # split within one day
        _, sagrada, port = album.map["stops"]
        self.assertTrue(all(0 < s["x"] < 1000 and 0 < s["y"] < 700 for s in (sagrada, port)) and port["y"] > sagrada["y"])  # the sea is at the bottom
        self.login()
        page = self.c.get("/galeria/2025-02-francja").text
        self.assertTrue(all(x in page for x in ("mozaika.css", "mozaika.js", 'id="shards"', "data-years", "Plan Cerdy", "Algieria", "openstreetmap.org")))
        self.assertNotIn("runner.js", page)
        self.assertEqual((page.count('class="step is-'), page.count('class="show-start"')), (2, 1))
        self.assertNotIn("mozaika", self.c.get("/galeria/2026-08-gruzja").text)
        story["styl"] = "../zly"  # only known looks are used
        self.assertEqual(album_from("x", {**read_index(self.remote)["2025-02-francja"], "story": story}).style, "")

    def test_film(self):
        folder = self.originals / "2026-08 Gruzja"
        (folder / "film").mkdir()
        (folder / "film" / "droga.mp4").write_bytes(b"0123456789")
        story = json.loads(json.dumps(self.STORY))
        story["przystanki"][0]["ciekawostki"] = [{"haslo": "Droga", "tekst": "x", "film": "droga"}]
        (folder / "opis.json").write_text(json.dumps(story), encoding="utf-8")
        self.sync()  # no poster yet: left out, the rest of the album is fine
        self.assertNotIn("Droga", [getattr(s, "title", "") for s in albums_from(read_index(self.remote))[0].chapters[0].scenes])
        Image.new("RGB", (1920, 1080)).save(folder / "film" / "droga.jpg", "JPEG")
        self.assertEqual(self.sync(), (1, 0, 0))
        album = albums_from(read_index(self.remote))[0]
        film = next(s.film for s in album.chapters[0].scenes if getattr(s, "film", None))
        self.assertEqual(len(album.photos), 2)  # not counted as a photo
        self.assertEqual((self.remote.root / f"{film.key}.mp4").read_bytes(), b"0123456789")
        url = self.local.url(f"{film.key}.mp4")
        self.assertEqual(self.c.get(url).status_code, 404)  # not without login
        with mock.patch.object(main, "gallery", Gallery(self.local)):
            self.login()
            self.assertIn(url, self.c.get("/galeria/2026-08-gruzja").text)
            part = self.c.get(url, headers={"Range": "bytes=2-4"})
            self.assertEqual((part.status_code, part.content, part.headers["content-type"]), (206, b"234", "video/mp4"))
        (folder / "film" / "droga.mp4").write_bytes(b"new")  # a new cut replaces the old one
        self.assertEqual(self.sync(), (1, 1, 0))
        self.assertEqual(len(list(self.remote.root.rglob("*.mp4"))), 1)

    def test_the_arrows_stay_at_one_height(self):
        """The person watching clicks on with a resting pointer, so no scene may move the arrows (see CLAUDE.md)."""
        css = "".join((Path(main.__file__).parent / "static/css" / f).read_text(encoding="utf-8") for f in ("gallery.css", "mozaika.css"))
        rules = [body for names, body in re.findall(r"([^{}]*)\{([^{}]*)\}", css) if re.search(r"\.step(?![\w-])[^ ,]*\s*(,|$)", names.strip())]
        placed = [b for b in rules if re.search(r"(^|[;\s])(top|bottom|margin-top|translate)\s*:", b)]
        self.assertEqual(len(placed), 1)
        self.assertIn("top: 50%", placed[0])

    def test_dates(self):
        at = lambda text: local_time({"taken": text}, "")  # noqa: E731
        self.assertEqual(polish_dates([at("2026:08:25 10:00:00"), None, at("2026:08:27 10:00:00")]), "25–27 sierpnia")
        self.assertEqual(polish_dates([at("2026:08:23 10:00:00"), at("2026:09:04 10:00:00")]), "23 sierpnia – 4 września")
        self.assertEqual(polish_dates([at("")]), "")

    def test_storage_down(self):
        self.login()
        with mock.patch.object(main, "gallery", Gallery(self.local)), \
                mock.patch.object(LocalStore, "get", side_effect=OSError):
            self.assertEqual(self.c.get("/galeria").status_code, 503)

    def test_sync_only_removes_when_told(self):
        self.assertEqual(self.sync(), (0, 0, 0))
        (self.originals / "2026-08 Gruzja" / "b.jpg").unlink()
        self.assertEqual(self.sync(), (0, 0, 1))
        self.assertIn("b.jpg", read_index(self.remote)["2026-08-gruzja"]["photos"])
        self.assertEqual(self.sync(remove=True), (0, 1, 0))
        self.assertEqual(len(list(self.remote.root.rglob("*.webp"))), 4)

    def test_changed_photo_replaces_the_old_one(self):
        Image.new("RGB", (800, 1200), "red").save(self.originals / "2025-02 Francja" / "a.jpg", "JPEG", quality=50)
        self.assertEqual(self.sync(), (1, 1, 0))
        self.assertEqual(read_index(self.remote)["2025-02-francja"]["photos"]["a.jpg"]["h"], 1200)

    def test_signature_matches_the_aws_documentation_example(self):
        url = presign("GET", "examplebucket.s3.amazonaws.com", "/test.txt", "AKIAIOSFODNN7EXAMPLE",
                      "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", datetime(2013, 5, 24, tzinfo=timezone.utc), 86400,
                      region="us-east-1")
        self.assertTrue(url.endswith("aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404"), url)

    def test_r2_links_are_stable_so_photos_can_be_cached(self):
        store = R2Store("https://acc.r2.cloudflarestorage.com/bucket", "bucket", "id", "secret")
        with mock.patch("app.gallery.time.time", return_value=1_800_000_000):
            first = store.url("a/b-s.webp")
        with mock.patch("app.gallery.time.time", return_value=1_800_000_060):
            self.assertEqual(store.url("a/b-s.webp"), first)
        self.assertTrue(first.startswith("https://acc.r2.cloudflarestorage.com/bucket/a/b-s.webp?"))


if __name__ == "__main__":
    unittest.main()
