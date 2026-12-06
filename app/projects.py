"""Content of the /projects page: things built outside the day job.

Screenshots live in app/static/img/projects/ as <name>-s.webp (900 px wide) and <name>-l.webp (full size).
`size` is the pixel size of the large copy; the small one has the same proportions.
A project without a screenshot gets a blank "work in progress" frame instead.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Shot:
    name: str
    size: tuple[int, int]
    alt: str

    @property
    def small_height(self) -> int:
        return round(900 * self.size[1] / self.size[0])


@dataclass(frozen=True)
class Project:
    slug: str
    name: str
    group: str                 # "tools" or "3d"
    kind: str                  # one line under the name
    teaser: str                # the short version, for the home page
    body: tuple[str, ...]      # paragraphs on the projects page
    stack: tuple[str, ...] = ()
    status: str = ""           # e.g. "Private tool · no public demo"
    shot: Shot | None = None
    link: str = ""             # public, playable version
    link_label: str = ""


PROJECTS: tuple[Project, ...] = (
    Project(
        slug="datanoter",
        name="DataNoter",
        group="tools",
        kind="Document AI for property data",
        teaser="Pulls structured data out of complex legal and financial documents using OCR and language models.",
        body=(
            "Reads scanned notarial deeds (up to 30 pages) and pulls out the transaction data with a language model. "
            "Nothing goes into the database unchecked: the flow is scans, then a verification step where a person "
            "reviews and corrects every field, then save.",
            "Around that core: a choice between a faster and a more thorough model, free-text hints for the AI "
            "(\"the price is in euro\"), a test mode with sample data that doesn't call the API, transactions "
            "imported from the public property price register, and user accounts with groups and usage limits.",
        ),
        stack=("Python", "Streamlit", "Gemini", "OCR"),
        status="Private tool · no public demo yet",
        shot=Shot("datanoter", (1747, 985), "DataNoter: the notarial deed analysis screen with model settings, "
                                            "notes for the AI and a scan upload field"),
    ),
    Project(
        slug="vetonco",
        name="Vetonco CRM",
        group="tools",
        kind="AI triage for a veterinary oncology practice",
        teaser="A workflow tool that sorts incoming documents, routes the data and schedules reports using AI APIs.",
        body=(
            "Referral emails arrive with a stack of PDFs: histopathology, bloodwork, heart echo, X-rays. The tool "
            "reads the message and its attachments, writes a short clinical summary with a confidence score, "
            "checks which tests are still missing and proposes a decision.",
            "Staff see everything on one screen: the inbox, the case, the correspondence and the documents. From "
            "there they accept or reject the case, file it, ask the owner for missing tests or reply directly.",
        ),
        stack=("AI APIs", "PDF documents"),
        status="Private tool · screenshot shows demo data",
        shot=Shot("vetonco", (1516, 954), "Vetonco CRM: an inbox of referral cases on the left and an open case "
                                          "with the AI summary, missing tests, attached documents and the owner's "
                                          "email on the right"),
    ),
    Project(
        slug="rtwet-3d",
        name="RTWet 3D",
        group="3d",
        kind="A 3D walkthrough of a veterinary radiotherapy centre",
        teaser="Walk through a radiotherapy centre in 3D, following a pet's cancer treatment step by step.",
        body=(
            "An interactive 3D model of a veterinary radiotherapy centre that walks a pet owner through their "
            "animal's treatment, from registration through the CT scan and planning to sessions on the "
            "accelerator. Six story scenarios, five characters with dialogue, a CT cross-section with a dose plan.",
            "There's also a free-walk mode across eight zones, with a minimap, a top-down view and wall collisions. "
            "It runs in the browser on a computer, tablet or phone, in Polish and English, and lowers the graphics "
            "quality on its own on weaker devices.",
        ),
        stack=("Three.js", "JavaScript", "Vite"),
        shot=Shot("rtwet", (1737, 1049), "RTWet 3D: a dog lying on the table of a linear accelerator during a "
                                        "radiotherapy session, with a minimap of the building and the step's "
                                        "description beside it"),
        link="https://rtwet-3d.onrender.com/",
        link_label="Try it in the browser",
    ),
    Project(
        slug="game",
        name="Untitled game",
        group="3d",
        kind="Personal project · work in progress",
        teaser="A game of my own I'm building in my spare time. More about it soon.",
        body=(
            "A game of my own that I'm building in my spare time. It doesn't have a name yet. "
            "Screenshots and a proper description will appear here once there's something worth showing.",
        ),
    ),
)

GROUPS: tuple[tuple[str, str, str], ...] = (
    ("tools", "Tools", "Software for real work: documents in, clean data out."),
    ("3d", "3D & games", "Where the code gets a camera and a floor plan."),
)
