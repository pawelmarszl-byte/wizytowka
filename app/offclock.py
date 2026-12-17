"""Content of the /off-the-clock page: trips, newest first, with their photos.

Originals live in Zdjecia/ (git-ignored), one folder per trip (`source`). tools/offclock_photos.py turns each of them
into two WebP copies in app/static/img/offclock/<folder>/: <name>-s.webp (long edge 900 px) and <name>-l.webp (2000 px).

`photos` are the trip's covers, shown on the page with a caption. Every other photo in the folder is picked up on its
own and appears in the trip's "see all" viewer, so a new photo only needs dropping into the folder and the script.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import cached_property, lru_cache
from pathlib import Path

from PIL import Image

PHOTO_DIR = Path(__file__).resolve().parent / "static" / "img" / "offclock"

_PL = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")


def web_name(filename: str) -> str:
    """'Gruzja_lodowiec.JPG' -> 'gruzja-lodowiec': the name of an original's web copies."""
    stem = Path(filename).stem.translate(_PL).lower()
    return re.sub(r"[^a-z0-9]+", "-", stem).strip("-")


@lru_cache(maxsize=None)
def _size(name: str) -> tuple[int, int]:
    with Image.open(PHOTO_DIR / f"{name}-l.webp") as im:  # reads the header only
        return im.size


@dataclass(frozen=True)
class Photo:
    name: str  # "<folder>/<web name>", e.g. "georgia/kazbek"
    alt: str
    caption: str = ""

    @property
    def size(self) -> tuple[int, int]:
        """Pixel size of the large copy; the small one has the same proportions."""
        return _size(self.name)

    @property
    def portrait(self) -> bool:
        return self.size[1] > self.size[0]

    @property
    def small_width(self) -> int:
        return round(900 * self.size[0] / max(self.size))


@dataclass(frozen=True)
class Trip:
    slug: str
    when: str            # not shown on the page; only keeps the trips in order, e.g. "08.2026"
    place: str
    country: str
    activity: str
    story: str
    photos: tuple[Photo, ...] = field(default_factory=tuple)  # the covers, in the order shown
    # pair | trio | solo (portrait beside the text) | aside (landscape beside the text) | with-map
    # | mosaic (three landscapes: one large, two stacked beside it)
    layout: str = "pair"
    rows: tuple[int, ...] = ()  # photos per row; empty means all of them in one row
    folder: str = ""     # web folder in app/static/img/offclock/
    source: str = ""     # folder of originals in Zdjecia/

    @property
    def photo_rows(self) -> tuple[tuple[Photo, ...], ...]:
        out, at = [], 0
        for n in self.rows or (len(self.photos),):
            out.append(self.photos[at:at + n])
            at += n
        return tuple(out)

    @cached_property
    def extras(self) -> tuple[Photo, ...]:
        """Photos in the trip's folder that aren't covers, in file-name order (camera numbers run in time order)."""
        covers = {p.name for p in self.photos}
        names = sorted(f"{self.folder}/{f.name[:-7]}" for f in (PHOTO_DIR / self.folder).glob("*-l.webp"))
        return tuple(Photo(n, f"{self.place}, {self.country}") for n in names if n not in covers)

    @property
    def gallery(self) -> tuple[Photo, ...]:
        """Everything from the trip, covers first: what the viewer steps through."""
        return self.photos + self.extras


TRIPS: tuple[Trip, ...] = (
    Trip("georgia", "08.2026", "Across the Caucasus", "Georgia", "Hiking",
         "A summer in the Caucasus instead of the Alps: Mestia in Svaneti, Omalo in Tusheti, and Kazbek showing up "
         "between the clouds. Long walks up the valleys until a glacier filled the whole frame.",
         (Photo("georgia/gruzja1", "Paweł on a green valley trail below a rocky, glaciated peak in the Caucasus",
                "Svaneti. The trail follows the river up to the ice."),
          Photo("georgia/gruzja-panorama-gory1", "Grey rock towers above green summer pastures under white clouds",
                "Rock towers over the summer pastures."),
          Photo("georgia/gruzja-lodowiec", "A glacier ending in a rock wall with a waterfall, forest below",
                "Where the glacier ends: meltwater over the rock band."),
          Photo("georgia/kazbek", "The snowy summit of Kazbek between clouds, above a dark moraine",
                "Kazbek, for the minute the cloud allowed."),
          Photo("georgia/kon-gruzja", "A white horse among thistles on a pasture in warm evening light",
                "Evening on the pasture. He came over to check the camera.")),
         "pair", (2, 3),
         folder="georgia", source="2026-08 Gruzja"),
    Trip("austria-2026", "05.2026", "By bike to the snow", "Hintertux, Zillertal, Austria", "Bike + ski touring",
         "By May the snow in the Zillertal has retreated to the head of the valley, up at Hintertux. So the skis go "
         "on the backpack, the bike does the valley road, and the skiing starts where the tarmac ends.",
         (Photo("austria-bike/austria-rowerem-na-narty", "Paweł on a bike on a mountain road with skis strapped to his backpack",
                "The approach. Skis on the pack, shorts on the rider."),
          Photo("austria-bike/dscf8073", "A cyclist with skis on his backpack leaning into a hairpin bend"),
          Photo("austria-bike/dscf8051", "A long waterfall dropping down a green valley side below snowy peaks"),
          Photo("austria-bike/dscf8056", "A skier climbing over patches of spring snow and dwarf pine"),
          Photo("austria-bike/dscf8060", "A wide valley with snow streaks on the slopes and a white peak at its head"),
          Photo("austria-bike/dscf7990", "A cairn of stones on the shore of a mountain lake")),
         "pair", (3, 3),
         folder="austria-bike", source="2026-05 Austria - rowerem na narty"),
    Trip("switzerland", "02.2026", "Swiss Alps", "Switzerland", "Downhill & ski touring",
         "A February trip to Switzerland: wide groomed slopes in the morning, and a pair of touring skis for "
         "everything the lifts don't reach.",
         (Photo("switzerland/szwajcaria1", "A snowy ridge in sunlight with dark valleys and heavy cloud behind",
                "Light on the ridge, weather in the valley."),
          Photo("switzerland/dscf7562", "Snowy mountains seen through a dark window frame"),
          Photo("switzerland/dscf7662", "Two people and a dog sitting on a ledge in the shade of a big tree, a snowy ridge behind"),
          Photo("switzerland/dscf7705", "A red train on a curve through a mountain meadow below a forested slope"),
          Photo("switzerland/szfajcaria-stoki", "Sunlit snow slopes with ski tracks below a rocky top and a deep blue sky",
                "Somebody got there first."),
          Photo("switzerland/szwajcaria2", "Paweł standing in the snow holding a yellow ski upright, mountains behind",
                "The yellow skis have seen most of this page.")),
         "pair", (3, 3),
         folder="switzerland", source="2026-02 Szwajcaria"),
    Trip("bieszczady", "01.2026", "Bieszczady Wysokie", "Bieszczady, Poland", "Ski touring",
         "The one I keep coming back to. Every winter I go to the Bieszczady for ski touring and by now I've done "
         "all the routes. No lifts, no queues, just the long bare ridges of the połoniny.",
         (Photo("bieszczady/bieszczady2", "Paweł on touring skis on a snowy ridge, forested hills to the horizon",
                "On the ridge in January."),
          Photo("bieszczady/bieszczady-panorama", "A sea of cloud filling the valleys, one wooded ridge rising out of it",
                "Above the cloud. The valleys stayed grey all day."),
          Photo("bieszczady/dscf3805", "A path through beech trees heavy with frost, the sun shining through the branches"),
          Photo("bieszczady/dscf3975", "A skier alone on a snowy track between tall bare beeches"),
          Photo("bieszczady/dscf3833", "A white dog leaping through fresh snow, frosted forest behind")),
         "pair", (2, 3),
         folder="bieszczady", source="2026-01 Bieszczady"),
    Trip("dolomites", "08–09.2025", "Tre Cime & via ferratas", "Dolomites, Italy", "Via ferrata",
         "A week of steel cables and limestone. Clipped in on the via ferratas, then a walk around the Tre Cime "
         "while the cloud sat on the summits.",
         (Photo("dolomites/dolomity2", "The three towers of Tre Cime di Lavaredo under heavy cloud",
                "Tre Cime di Lavaredo."),
          Photo("dolomites/dolomity1", "Carabiners clipped to a via ferrata cable with Dolomite towers behind",
                "Two carabiners, one cable, a lot of air."),
          Photo("dolomites/dscf1385", "A hiker on a scree path at the foot of a huge shaded limestone wall"),
          Photo("dolomites/dscf1446", "Paweł sitting on a grassy ledge next to his backpack, looking out at limestone cliffs")),
         "pair", (2, 2),
         folder="dolomites", source="2025-08 Dolomity"),
    Trip("istria", "08.2025", "Around Istria", "Italy · Slovenia · Croatia", "Cycling",
         "The whole peninsula in four days, Trieste to Trieste. Down the west coast, around the southern tip and "
         "back up the other side, with the Adriatic on one shoulder nearly all the way.",
         (Photo("istria/chorwacja-rower-istria", "Paweł in a cycling jersey holding a helmet at sunset, sea and hills behind",
                "Evening light, day's riding done."),),
         "with-map",
         folder="istria", source="2025-08 Istria rowerem"),
    Trip("austria", "04.2025", "Penken", "Zillertal, Austria", "Skiing",
         "Late April on the Penken. The season was ending: more rock than snow on the ridge, and the big white "
         "peaks only in the distance.",
         (Photo("austria-penken/austria-penken", "A rocky ridge with patches of snow and a snowy mountain range under clouds",
                "End of the season above the Zillertal."),
          Photo("austria-penken/austria-panorama", "A snowy peak glowing orange in the last light above a dark valley",
                "Last light over the valley."),
          Photo("austria-penken/dscf5514", "A ski tourer with skis on his backpack below a ridge of rock and spring snow"),
          Photo("austria-penken/dscf5364", "A dog running down the last strip of snow towards the valley station"),
          Photo("austria-penken/dscf5582", "Two climbers on a via ferrata up a grey rock wall among green trees")),
         "pair", (2, 3),
         folder="austria-penken", source="2025-04 Austria - Penken"),
    Trip("france", "02.2025", "Les 3 Vallées", "French Alps", "Downhill",
         "A week of downhill in the Three Valleys, one of the largest linked ski areas there is. Long days, black "
         "runs, and one local who watched it all from the trees.",
         (Photo("france/francja1", "Ski slopes and a snowy peak, with a black piste marker reading Lac Noir 7",
                "Lac Noir, marker 7."),
          Photo("france/francja-stoki", "Snowy peaks and pistes under a cloudless dark blue sky",
                "Not a cloud for days."),
          Photo("france/francja-pies", "A brown and white dog sitting in deep snow among bare branches",
                "Not everyone was there for the skiing."),
          Photo("france/dscf4948", "A ski tourer with a red backpack in a wide snowy valley between rocky peaks"),
          Photo("france/dscf4820", "An empty chairlift seat hanging over snowy mountains under streaked clouds"),
          Photo("france/dscf4926", "Dark snowy ridges below a sky of thin clouds lit pink at dusk")),
         "pair", (3, 3),
         folder="france", source="2025-02 Francja"),
    Trip("norway", "03.2023", "Tromsø", "Northern Norway", "Ski touring",
         "North of the Arctic Circle in March, where the snow runs all the way down to the fjord.",
         (Photo("norway/norwegia1", "A fjord seen through bare birches, with snowy mountains on the far shore",
                "Tromsø. Taken on a phone, before the Fuji."),),
         "aside",
         folder="norway", source="2023-03 Norwegia"),
    Trip("slovenia", "09.2022", "Triglav", "Julian Alps, Slovenia", "Via ferrata",
         "Triglav, the highest peak in Slovenia. Helmet, harness, a steel cable and a long way down to the valley.",
         (Photo("slovenia/slowenia1", "A climber in a helmet on a via ferrata, with a deep valley and peaks behind",
                "On the cable in the Julian Alps."),),
         "aside",
         folder="slovenia", source="2022-09 Slowenia"),
)

# Shown on the home page as a teaser for the full page.
TEASER: tuple[Photo, ...] = (TRIPS[3].photos[0], TRIPS[4].photos[0], TRIPS[0].photos[3])
