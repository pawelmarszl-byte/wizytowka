import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

os.environ["LEDGERLY_FAST"] = "1"

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app import main  # noqa: E402
from app.gallery import Gallery, LocalStore, R2Store, presign, read_index  # noqa: E402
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
