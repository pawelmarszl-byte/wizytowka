# Ledgerly

**A small finance back-office tool that reads bank statement PDFs, posts them to the ledger and proves the books match the bank.**

[![CI](https://github.com/pawelmarszl-byte/wizytowka/actions/workflows/ci.yml/badge.svg)](https://github.com/pawelmarszl-byte/wizytowka/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-3b4fd8)
![FastAPI + HTMX](https://img.shields.io/badge/FastAPI-HTMX-3b4fd8)

### ▶ [Try the live demo](https://pawelmarszalek.onrender.com/demo) · [About the author](https://pawelmarszalek.onrender.com)

> Hosted on Render's free tier. If nobody has visited for a while, **the first load takes ~30 seconds** while the server wakes up.
> Everything is fictional: the bank, the company and every number.

![Overview](docs/screenshots/overview.png)

---

## The problem

Every company has to show that its books agree with its bank account. Done by hand, that means downloading
statements, retyping lines into the accounting system and hunting for differences in spreadsheets. It's slow, and
the classic mistakes slip through: a payment booked twice, two digits swapped, an entry dated a day late.

I built an internal tool that automates this for my own work in finance. **Ledgerly is a public rewrite of that
idea**, built from scratch on invented data so anyone can try it.

## What you can do in the demo

| | |
|---|---|
| **Watch statements arrive** | Three PDFs from the (fictional) Harbor Bank are waiting. Post one and a fresh statement arrives about 40 seconds later. |
| **Open the real PDF** | Every statement is a genuine PDF ([sample](docs/sample-statement.pdf)) that Ledgerly parses back from text. |
| **Approve bookings** | Each line gets a suggested account from simple rules. Lines no rule recognises wait for you, with a hint. |
| **Repair a broken statement** | One PDF prints a line in an old format. The balance check (opening + lines ≠ closing) catches it and blocks posting until you fix it. |
| **Reconcile** | Bank vs. ledger, line by line. Four planted mistakes are found, explained in plain English and fixed with correcting entries. |
| **Close the accruals** | Settle last month's estimates against real invoices (exact, within tolerance, over tolerance with a reason, never invoiced), book this month's accruals from contracts and invoice history, then tie the accrued-expenses account and sign off. |
| **Break things** | Click a dot in the status bar to simulate an outage (bank, data warehouse, ERP) and see how the app behaves. |

A *Things to try* checklist in the sidebar guides first-time visitors.

The site root (`/`) is a personal page about the author, with Ledgerly as the featured project and a downloadable
CV; the app itself lives under `/demo`. A second personal page, [`/off-the-clock`](https://pawelmarszalek.onrender.com/off-the-clock),
shows trips and photos in its own dark theme, with a map of Europe and a photo viewer.

Both pages have a few small, dependency-free animations on the same theme: an ID badge that drops in on a lanyard
and can be dragged around (2D Verlet physics), figures that roll in like an adding machine, roles that get a
POSTED stamp, a bank-vs-ledger chart that fixes its own mistakes, a receipt when you copy the email address, and
luggage tags that sway as you scroll the trips. With `prefers-reduced-motion` or without JS everything is shown
still, in its final state.

<p>
  <img src="docs/screenshots/statement-check.png" width="64%" alt="Statement that doesn't add up">
  <img src="docs/screenshots/mobile.png" width="22%" alt="Mobile view">
</p>

![Reconciliation](docs/screenshots/reconciliation.png)

## How it works

```
 ┌──────────────┐  PDF   ┌─────────────┐  suggested   ┌──────────┐
 │ Harbor Bank  │ ─────► │  PDF parser │ ───────────► │  Review  │ ── post ──┐
 │ (simulated)  │        │ + balance   │   accounts   │  (you)   │           ▼
 └──────────────┘        │   check     │              └──────────┘     ┌──────────┐
                         └─────────────┘                               │  Ledger  │
                                                                       └────┬─────┘
                ┌──────────────────────────────────────────────────────────┘
                ▼
       ┌──────────────────┐   per-reference comparison:  matched · duplicate ·
       │  Reconciliation  │   wrong amount · wrong day · ledger-only · unposted
       └──────────────────┘   → plain-English explanation + correcting entry
```

* **Server-rendered UI with HTMX.** Every click returns a small HTML fragment. No front-end framework and no
  build step; JavaScript only adds icons, toasts and chart hover.
* **Real PDF round-trip.** `fpdf2` renders statements and `pypdf` reads them back. The "doesn't add up" check is
  computed from parsed text, not scripted.
* **Reconciliation by shape.** For each transaction reference the bank's `{date: amount}` map is compared with the
  ledger's. The *shape* of the difference identifies the mistake (same total on another day = timing; N× the amount =
  duplicate, …). Fixes are new correcting entries, so the audit trail stays intact.
* **Accruals as a three-step process.** Last month's accruals are reversed on day 1 and settled against the real
  invoices; differences above a 5 % tolerance need a reason. This month's proposals show their basis (contract,
  3-month average, annual fee / 12, carried forward). A proposal for a cost that is already invoiced blocks booking,
  and the 2400 roll-forward must tie to the ledger before sign-off locks the period.
* **Charts drawn on the server** as SVG (no chart library). The colour pair was checked for colour-blind separation
  in light and dark mode.
* **Isolated sessions.** Each visitor gets an in-memory copy of the month (cookie-keyed, expires after 3 h), so many
  people can click at once without seeing each other's changes. This suits a free host with an ephemeral disk.
* **Deterministic data.** One seed generates the whole month, including the planted mistakes, so tests and
  screenshots are reproducible.

## Project layout

```
app/
  domain/            pure Python, no web code
    generator.py     fictional month of bank data + planted bookkeeping mistakes
    statement_pdf.py render a statement PDF and parse it back
    posting.py       rule-based account suggestions
    reconciliation.py bank vs. ledger comparison and correcting entries
    accruals.py      month-end accruals: settle, propose, book, roll-forward, sign-off
  state.py           per-visitor session: arrivals, outages, postings, missions
  offclock.py        content of /off-the-clock: trips, stories, photos and their layout
  main.py            FastAPI routes: personal page at /, /off-the-clock, the demo at /demo (+ HTMX fragments)
  web/chart.py       server-side SVG chart
  web/home_chart.py  the small bank-vs-ledger chart on the personal page
  templates/         Jinja2 pages and partials
  static/            CSS, a little JS (lanyard.js, home-motion.js, offclock-motion.js), vendored htmx + lucide icons
tests/               domain, HTTP flow, and a "no real company names" guard
```

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
# open http://127.0.0.1:8000
```

Tests: `python -m unittest discover tests` (set `LEDGERLY_FAST=1` to skip the simulated network delay; the
web tests do this automatically).

## Editing the Off the clock page

All text lives in `app/offclock.py`; the template and CSS don't need touching for a new photo.

**Adding photos to a trip:** drop the originals into the trip's folder in `Zdjecia/` (git-ignored, e.g.
`Zdjecia/2026-08 Gruzja/`) and run `.venv/Scripts/python tools/offclock_photos.py`. It writes two WebP copies
without metadata, uncropped, into `app/static/img/offclock/<folder>/` (`<name>-s.webp`, long edge 900 px, and
`<name>-l.webp`, 2000 px; `<name>` is the file name in lower case with dashes). Every photo in the folder shows up in
the trip's "See all N photos" viewer, in file-name order. To take one off the page, move its original out of the
folder (or into a sub-folder of it) and run the script again: it deletes web copies that have no original. A cover
must also come out of the trip's `photos`.

**Choosing the covers** (the 1–5 photos shown on the page with a caption): list them in the trip's `photos` as
`Photo("<folder>/<name>", alt text, caption)` and pick the `layout`: `pair` / `trio` (one row, equal height), `solo`
(one portrait beside the text), `aside` (one landscape beside the text), `mosaic` (three landscapes, one large) or
`with-map` (Istria route). For more than one row set `rows`, e.g. `(2, 3)`.

**A new trip:** a `Trip(...)` in `TRIPS` with `folder=` (web folder) and `source=` (folder in `Zdjecia/`), and a pin in
`app/templates/partials/offclock_map.html` with `href="#<slug>"`.

`tests/test_web.py` checks that every photo has both files, that there are no dates on the page, and every map pin points at an existing chapter.

## Editing the Projects page

`/projects` and the "Other things I've built" cards on the home page both read `app/projects.py`.

1. Save the screenshot as two WebP copies in `app/static/img/projects/`: `<name>-s.webp` (900 px wide) and
   `<name>-l.webp` (full size, at most 2000 px wide). Hide anything personal first (e-mail, real client data).
2. Give the project `shot=Shot(name, (width, height) of the large copy, alt text)`. Without a shot the project
   shows a blank "work in progress" frame.
3. `group` is `tools` or `3d`; `teaser` is the one sentence on the home page, `body` the paragraphs on `/projects`.
   `link` adds a "try it" button.

The portrait on the home page is `app/static/img/author-{520,960}.{jpg,webp}` (square); the link preview card
`og-card.jpg` contains the same photo and has to be updated with it.

## Adding photos to the gallery

`/galeria` shows photo albums behind a simple shared login (`app/gallery.py`; override it with `GALLERY_USER` and
`GALLERY_PASSWORD`). The photos are not in this repo: they live in a private Cloudflare R2 bucket.

1. Put the originals in `Galeria/<album>/` (git-ignored). A leading date, as in `2026-08 Gruzja`, only sets the order.
2. Run `.venv/Scripts/python tools/galeria.py`. It makes WebP copies without metadata and uploads the new ones; the
   page picks them up within a minute, without a deploy. Add `--usun` to take down photos you deleted from the folder.

An album is a wall that scrolls sideways, one photo per screen. An optional `opis.json` in its folder turns it into a story: stops
with dates, a text, a paper cut-out and facts between the photos, captions, historical photos from a `dawniej/` sub-folder, films from `film/`, and a map with a car that follows the scrolling. Photos join a stop by
the date they were taken. The fields are described in `tools/galeria.py`, the cut-outs are in
`app/templates/partials/gallery_motif.html`, and the map outlines (Natural Earth, public domain) in `app/maps/`.

With `"styl": "mozaika"` a story is drawn in broken tiles instead of cut paper (`app/static/css/mozaika.css`, `app/static/js/mozaika.js`,
`app/templates/partials/gallery_mosaic.html`). `tools/mozaika.py` generates the tiles. The map of Barcelona is © OpenStreetMap contributors (ODbL).

For a TV: the arrows at the sides work with the pointer of a remote, and "Pokaz" on the first scene runs the album by itself in full screen. OK or a click stops it.

The script reads `R2_ENDPOINT`, `R2_BUCKET`, `R2_ACCESS_KEY_ID` and `R2_SECRET_ACCESS_KEY` from `.env`; the site needs
the same four variables on Render (a read-only token is enough there). Without them everything works from
`.galeria-web/` on disk, which is handy for a local preview.

## Deploy your own (free)

1. Push this repo to GitHub.
2. On [render.com](https://render.com): **New → Blueprint** → pick the repo. `render.yaml` sets everything up
   (free web service, health check at `/healthz`).

## Tech

Python 3.12 · FastAPI · Jinja2 · HTMX · fpdf2 · pypdf · SVG · CSS view transitions · GitHub Actions · Render

---

**Author:** Paweł Marszałek · [LinkedIn](https://www.linkedin.com/in/pawe%C5%82-marsza%C5%82ek-02928b98/)

<sub>All names, accounts and amounts are randomly generated. Harbor Bank and Ledgerly Demo Ltd. are fictional.</sub>
