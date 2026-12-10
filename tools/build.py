"""Build the Wiki Loves Earth Bangladesh website from content/*.md.

Usage (from the repository root):
    python tools/build.py

Writes index.html, one folder per page, sitemap.xml and robots.txt at the
repository root, ready for GitHub Pages. See content/README.md for the
Markdown conventions this script understands.
"""
from __future__ import annotations

import hashlib
import html
import re
from pathlib import Path
from urllib.parse import quote

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
TEMPLATE = ROOT / "templates" / "base.html"
SITE_URL = "https://wlebd.korikath.org"
LICENCE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
COMMONS = "https://commons.wikimedia.org/wiki/"
ASSET_VERSION = "10"

NAV = [("Home", "/"), ("Winners", "/winners/"), ("Gallery", "/gallery/"), ("The 2024 edition", "/2024/"), ("Our brand", "/brand/")]
FOOTER_NAV = NAV + [("Licence", "/licence/")]   # the licence is linked from the footer only
STAT_RE = re.compile(r"^\*\*([~\d][^*]*)\*\*\s*(.*)$")
SHADOWS = ["green", "red", "charcoal"]


# ---------- inline ----------

def inline(text: str, heading: bool = False) -> str:
    """Escape text and render links, bold, italics and (in headings) the red keyword."""
    links: list[str] = []

    def keep_link(m: re.Match) -> str:
        label, url = m.group(1), m.group(2)
        ext = url.startswith("http")
        attrs = f' href="{html.escape(url)}"' + (' rel="noopener"' if ext else "")
        links.append(f"<a{attrs}>{inline(label)}</a>")
        return f"\x00{len(links) - 1}\x00"

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", keep_link, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    if heading:
        text = re.sub(r"_(.+?)_", r'<span class="kw">\1</span>', text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: links[int(m.group(1))], text)


# ---------- blocks ----------

def parse_blocks(md: str) -> list[dict]:
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    lines = md.splitlines()
    blocks: list[dict] = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        if m := re.match(r"^(#{1,3})\s+(.*?)(?:\s+\{\.([\w-]+)\})?$", line):
            blocks.append({"t": f"h{len(m.group(1))}", "text": m.group(2), "cls": m.group(3)})
            i += 1
        elif line.startswith("::"):
            blocks.append({"t": "directive", "name": line[2:].strip()})
            i += 1
        elif line.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> ").strip())
                i += 1
            text = re.sub(r"^\*\*Callout:\*\*\s*", "", " ".join(buf))
            blocks.append({"t": "callout", "text": text})
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-*:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            blocks.append({"t": "table", "rows": [r for r in rows if any(r)]})
        elif re.match(r"^([-*]|\d+\.)\s+", line):
            ordered = bool(re.match(r"^\d+\.", line))
            items = []
            while i < len(lines) and re.match(r"^([-*]|\d+\.)\s+", lines[i]):
                items.append(re.sub(r"^([-*]|\d+\.)\s+", "", lines[i]).strip())
                i += 1
            blocks.append({"t": "olist" if ordered else "list", "items": items})
        else:
            buf = []
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#|>|\||[-*]\s|\d+\.\s|::)", lines[i]):
                buf.append(lines[i].strip())
                i += 1
            blocks.extend(split_actions(buf))
    return blocks


def split_actions(buf: list[str]) -> list[dict]:
    """Lines that are only a [[button]](url) or a [text link →](url) become actions."""
    out: list[dict] = []
    para: list[str] = []
    for ln in buf:
        badge = re.fullmatch(r"\[★\s*(.+?)\]\((\S+?)\)", ln)
        if badge:
            if para:
                out.append({"t": "p", "text": " ".join(para)})
                para = []
            out.append({"t": "badge", "text": badge.group(1), "url": badge.group(2)})
            continue
        b = re.fullmatch(r"\[\[(.+?)\]\]\((\S+?)\)", ln)
        s = re.fullmatch(r"\[(.+?)\s*→\]\((\S+?)\)", ln)
        if b or s:
            if para:
                out.append({"t": "p", "text": " ".join(para)})
                para = []
            out.append({"t": "action", "kind": "button" if b else "link", "text": (b or s).group(1), "url": (b or s).group(2)})
        else:
            para.append(ln)
    if para:
        out.append({"t": "p", "text": " ".join(para)})
    return out


# ---------- rendering ----------

def is_eyebrow(b: dict) -> bool:
    """An eyebrow is a short, lowercase, italic-only line just before a heading."""
    return b["t"] == "p" and bool(re.fullmatch(r"\*[a-z0-9][^*]*\*", b["text"]))


def slug(text: str) -> str:
    plain = re.sub(r"[_*]", "", text).lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def heading(level: int, text: str) -> str:
    anchor = f' id="{slug(text)}"' if level == 2 else ""
    return f"<h{level}{anchor}>{inline(text, heading=True)}</h{level}>"


def stat_items(pairs: list[tuple[str, str]]) -> str:
    items = "".join(f'<div class="stat"><dt>{html.escape(n)}</dt><dd>{inline(label)}</dd></div>' for n, label in pairs)
    return f'<dl class="stats">{items}</dl>'


def render_action(b: dict) -> str:
    url = html.escape(b["url"])
    ext = ' rel="noopener"' if b["url"].startswith("http") else ""
    if b["kind"] == "button":
        return f'<a class="btn" href="{url}"{ext}>{inline(b["text"])}</a>'
    return f'<a class="text-link" href="{url}"{ext}>{inline(b["text"])} <span aria-hidden="true">→</span></a>'


UPLOAD = "https://upload.wikimedia.org/wikipedia/commons/"

# Every photo placed on the site, as (file, is_winner, page). Winning entries may
# appear wherever prizes are shown; every other photo may appear only once on the
# whole site and never repeat a winner. main() checks this after building.
PLACED: list[tuple[str, bool, str]] = []
PAGE = {"url": "/"}


def place(file: str, winner: bool) -> None:
    PLACED.append((file, winner, PAGE["url"]))


def commons_img(file: str, width: int) -> str:
    """Direct URL on Wikimedia's media server: the original file (width 0) or a thumbnail."""
    name = file.replace(" ", "_")
    h = hashlib.md5(name.encode("utf-8")).hexdigest()
    path = f"{h[0]}/{h[:2]}/{quote(name)}"
    if not width:
        return UPLOAD + path
    thumb = f"{width}px-{quote(name)}" + (".jpg" if name.lower().endswith((".webm", ".ogv")) else "")
    if name.lower().endswith((".webm", ".ogv")):
        thumb = f"{width}px--{quote(name)}.jpg"
    return f"{UPLOAD}thumb/{path}/{thumb}"


def photo(item: dict, n: int, width: int = 960, winner: bool = False) -> str:
    """One photo, in full colour, with its credit."""
    file = item["file"]
    place(file, winner)
    page = COMMONS + "File:" + quote(file.replace(" ", "_"))
    title = item.get("title") or Path(file).stem
    award = f'<span class="award">{html.escape(item["award"])}</span>' if item.get("award") else ""
    return (
        f'<figure class="photo shadow-{SHADOWS[n % len(SHADOWS)]}">'
        f'<a class="photo-frame" href="{page}" rel="noopener">'
        f'<img src="{commons_img(file, width)}" alt="{html.escape(item.get("alt", title))}" loading="lazy" width="{width}" height="{width * 3 // 4}"></a>'
        f'<figcaption>{award}<span class="photo-title">{html.escape(title)}</span>'
        f'<span class="credit">Photo: {html.escape(item["author"])}, '
        f'<a href="{page}" rel="noopener">CC BY-SA 4.0</a>, via Wikimedia Commons</span></figcaption></figure>'
    )


def commons_page(file: str) -> str:
    return COMMONS + "File:" + quote(file.replace(" ", "_"))


MEDAL = {1: "gold", 2: "silver", 3: "bronze"}


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def world_item(m: dict, n: int, big: bool = False) -> str:
    """A prize-winning entry: medal ribbon, photo or video, credit."""
    place(m["file"], True)
    page = commons_page(m["file"])
    medal = MEDAL.get(m.get("rank"), "honour")
    if m.get("video"):
        media = (
            f'<div class="photo-frame video-frame"><video controls preload="none" '
            f'poster="{commons_img(m["file"], 1280 if big else 960)}" src="{commons_img(m["file"], 0)}">'
            f'<a href="{page}">Watch {html.escape(m["title"])} on Commons</a></video></div>'
        )
    else:
        media = (
            f'<a class="photo-frame" href="{page}" rel="noopener"><img src="{commons_img(m["file"], 1280 if big else 960)}" '
            f'alt="{html.escape(m["title"])}" loading="lazy" width="960" height="720"></a>'
        )
    return (
        f'<figure class="photo world-item medal-{medal}{" is-big" if big else ""} shadow-{SHADOWS[n % len(SHADOWS)]}">'
        f'<p class="ribbon"><span class="ribbon-year">{m["year"]}</span>{html.escape(m["award"])}</p>{media}'
        f'<figcaption><span class="photo-title">{html.escape(m["title"])}</span>'
        f'<span class="credit">{"Video" if m.get("video") else "Photo"}: {html.escape(m["author"])}, '
        f'<a href="{page}" rel="noopener">CC BY-SA 4.0</a>, via Wikimedia Commons</span></figcaption></figure>'
    )


def world(ctx: dict, arg: str) -> str:
    data = ctx["world"]
    if arg == "spotlight":
        items = [m for m in data["media"] if m.get("featured")]
        photos = [m for m in items if not m.get("video")]
        videos = [m for m in items if m.get("video")]
        big, rest = photos[0], photos[1:]
        return (
            f'<div class="spotlight">{world_item(big, 0, big=True)}'
            f'<div class="spotlight-side">{"".join(world_item(m, k + 1) for k, m in enumerate(rest))}</div></div>'
            f'<div class="video-row">{"".join(world_item(m, k + 3) for k, m in enumerate(videos))}</div>'
        )
    if arg == "people":
        cards = "".join(
            f'<li class="honour"><span class="honour-year">{p["year"]}</span>'
            f'<strong>{html.escape(p["award"])}</strong>'
            f'<a href="{COMMONS}User:{quote(p["user"].replace(" ", "_"))}" rel="noopener">{html.escape(p["user"])}</a>'
            f'<span>{html.escape(p["detail"])}</span></li>'
            for p in data["people"]
        )
        return f'<ul class="honours">{cards}</ul>'
    if arg == "all":
        items = data["media"]
    elif arg == "others":
        items = [m for m in data["media"] if not m.get("featured")]
    elif arg == "mentions":
        return gallery([{"file": m["file"], "author": m["author"], "award": f'Honourable mention, {m["year"]}'} for m in data["mentions"]])
    else:
        titled = arg.endswith(" titled")
        year = int(arg.split()[0])
        items = [m for m in data["media"] if m["year"] == year]
        people = [p for p in data["people"] if p["year"] == year]
        if titled:
            body = f'<div class="world-grid">{"".join(world_item(m, k) for k, m in enumerate(items))}</div>'
        else:
            body = collage([sized({**m, "medal": MEDAL.get(m.get("rank"), "honour")}) for m in items], winner=True)
        if people:
            body += '<ul class="honours">' + "".join(
                f'<li class="honour"><span class="honour-year">{p["year"]}</span><strong>{html.escape(p["award"])}</strong>'
                f'<a href="{COMMONS}User:{quote(p["user"].replace(" ", "_"))}" rel="noopener">{html.escape(p["user"])}</a>'
                f'<span>{html.escape(p["detail"])}</span></li>' for p in people) + "</ul>"
        season = data["seasons"][year]
        context = (f'<p class="world-context">Against {season["entries"]:,} entries from {season["countries"]} countries. '
                   f'Bangladesh shared {season["bangladesh"]:,} of them, the {ordinal(season["rank"])} most of any country.</p>')
        return (f'<h3 class="world-year">{year}</h3>{context}' if titled else "") + body
    return f'<div class="world-grid">{"".join(world_item(m, k) for k, m in enumerate(items))}</div>'


def slider(ctx: dict) -> str:
    """Every international and regional prize, one slide each, featured first."""
    data = ctx["world"]
    items = sorted(data["media"], key=lambda m: not m.get("featured"))  # stable: keeps the order in world.yml
    slides = []
    for n, m in enumerate(items):
        season = data["seasons"][m["year"]]
        place(m["file"], True)
        page = commons_page(m["file"])
        if m.get("video"):
            media = (f'<video controls preload="none" poster="{commons_img(m["file"], 1280)}" '
                     f'src="{commons_img(m["file"], 0)}"><a href="{page}">Watch on Commons</a></video>')
        else:
            media = (f'<a href="{page}" rel="noopener" tabindex="-1"><img src="{commons_img(m["file"], 1280)}" '
                     f'alt="{html.escape(m["title"])}" loading="{"eager" if n == 0 else "lazy"}" width="1280" height="853"></a>')
        slides.append(
            f'<figure class="slide medal-{MEDAL.get(m.get("rank"), "honour")}" id="prize-{n + 1}" aria-roledescription="slide" aria-label="{n + 1} of {len(items)}">'
            f'<div class="slide-media shadow-{SHADOWS[n % len(SHADOWS)]}">{media}</div>'
            f'<figcaption class="slide-info"><p class="ribbon"><span class="ribbon-year">{m["year"]}</span>{html.escape(m["award"])}</p>'
            f'<p class="slide-title">{html.escape(m["title"])}</p>'
            f'<p class="slide-context">Chosen from {season["entries"]:,} entries from {season["countries"]} countries.</p>'
            f'<p class="credit">{"Video" if m.get("video") else "Photo"}: {html.escape(m["author"])}, '
            f'<a href="{page}" rel="noopener">CC BY-SA 4.0</a>, via Wikimedia Commons</p></figcaption></figure>'
        )
    dots = "".join(f'<a href="#prize-{k + 1}" class="dot" aria-label="Prize {k + 1}"></a>' for k in range(len(items)))
    return (
        '<div class="slider" data-slider><div class="slides" tabindex="0" aria-label="International and regional prizes won from Bangladesh">'
        + "".join(slides)
        + '</div><div class="slider-nav"><button type="button" class="slider-btn" data-prev aria-label="Previous prize">←</button>'
        f'<div class="dots">{dots}</div>'
        '<button type="button" class="slider-btn" data-next aria-label="Next prize">→</button></div></div>'
    )


SIZES: dict = {}   # file -> [width, height] of prize-winning files, from data/sizes.yml
PLACE_MEDAL = {"first place": "gold", "second place": "silver", "third place": "bronze"}


def collage(items: list[dict], winner: bool = False) -> str:
    """Photos edge to edge with no gaps and no cropping, in rows of one height that fill the
    page width; each photo's width follows its shape. Credits sit in a corner of each photo,
    and prizes in a medal ribbon in the top corner. Items need file, w, h, title and author;
    award, year, medal and video are optional."""
    target = 3.4                     # sum of width/height ratios in a row: about three landscape photos
    ratios = [p["w"] / p["h"] for p in items]
    k = max(1, round(sum(ratios) / target))   # number of rows
    rows: list[list[dict]] = [[] for _ in range(k)]
    run = 0.0
    for p, r in zip(items, ratios):
        # put each photo in the row its middle falls in, so the rows come out evenly balanced
        rows[min(k - 1, int((run + r / 2) / sum(ratios) * k))].append(p)
        run += r
    rows = [row for row in rows if row]
    out = []
    for row in rows:
        total = sum(q["w"] / q["h"] for q in row)
        figs = []
        for p in row:
            place(p["file"], p.get("winner", winner))
            page = commons_page(p["file"])
            ratio = p["w"] / p["h"]
            vw = round(100 * ratio / total)
            if p.get("video"):
                media = (f'<video controls preload="none" poster="{commons_img(p["file"], 1280)}" src="{commons_img(p["file"], 0)}">'
                         f'<a href="{page}">Watch {html.escape(p["title"])} on Commons</a></video>')
            else:
                media = (f'<a href="{page}" rel="noopener"><img src="{commons_img(p["file"], 960)}" '
                         f'srcset="{commons_img(p["file"], 500)} 500w, {commons_img(p["file"], 960)} 960w, {commons_img(p["file"], 1280)} 1280w" '
                         f'sizes="(max-width: 600px) 100vw, {vw}vw" alt="{html.escape(p["title"])}" loading="lazy" width="960" height="{round(960 / ratio)}"></a>')
            ribbon = ""
            if p.get("award"):
                year = f'<span class="ribbon-year">{p["year"]}</span>' if p.get("year") else ""
                ribbon = f'<p class="ribbon">{year}{html.escape(p["award"])}</p>'
            medal = f' medal-{p["medal"]}' if p.get("medal") else ""
            video = " is-video" if p.get("video") else ""
            figs.append(
                f'<figure class="mosaic-item{medal}{video}" style="flex-grow:{ratio:.4f};aspect-ratio:{p["w"]}/{p["h"]}">'
                f'{media}{ribbon}<figcaption><span class="photo-title">{html.escape(p["title"])}</span> '
                f'<span class="credit">{html.escape(p["author"])}{", " + str(p["year"]) if p.get("year") and not p.get("award") else ""}, '
                f'<a href="{page}" rel="noopener">CC BY-SA 4.0</a></span></figcaption></figure>'
            )
        out.append(f'<div class="mosaic-row">{"".join(figs)}</div>')
    return f'<div class="mosaic">{"".join(out)}</div>'


def sized(item: dict) -> dict:
    w, h = SIZES[item["file"]]
    return {**item, "w": w, "h": h}


def mosaic(ctx: dict, which: str) -> str:
    """Featured pictures and quality images, as a collage. `recognised` shows all of them, prize winners
    included (with a ribbon naming the recognition); the other options leave winners out."""
    photos = ctx["gallery"]["photos"]
    if which == "recognised":
        items = ctx["gallery"].get("recognised_winners", []) + photos
        items = sorted(items, key=lambda p: not p.get("featured"))   # the featured picture first
        out = []
        for p in items:
            it = dict(p, winner=p["file"] in ctx["winner_files"])
            if p.get("featured"):
                it["award"] = "Featured picture"
            out.append(it)
        return collage(out)
    if which == "featured":
        photos = [p for p in photos if p["featured"]]
    elif which == "quality":
        photos = [p for p in photos if not p["featured"]]
    photos = [p for p in photos if p["file"] not in ctx["winner_files"]]  # winners are shown with their prizes
    return collage(photos)


def winners_collage(items: list[dict]) -> str:
    """A national edition's winners (front matter `winners:`), as a collage with their places."""
    return collage([
        sized({**it, "title": it.get("title") or Path(it["file"]).stem,
               "medal": PLACE_MEDAL.get(str(it.get("award", "")).lower())})
        for it in items
    ], winner=True)


def gallery(items: list[dict], winner: bool = False) -> str:
    return f'<div class="gallery">{"".join(photo(it, n, winner=winner) for n, it in enumerate(items))}</div>'


def edition_cards(editions: list[dict], with_photos: bool = True) -> str:
    cards = []
    for n, e in enumerate(editions):
        fm = e["fm"]
        cover = fm.get("card_photo") if with_photos else None
        if cover:
            place(cover["file"], False)
        img = (
            f'<div class="photo shadow-{SHADOWS[n % len(SHADOWS)]}"><a class="photo-frame" href="{e["url"]}" tabindex="-1">'
            f'<img src="{commons_img(cover["file"], 960)}" alt="" loading="lazy" width="640" height="480"></a></div>'
            if cover else ""
        )
        cards.append(
            f'<article class="edition-card">{img}'
            f'<p class="edition-year">{html.escape(str(fm["year"]))}</p>'
            f'<h3><a href="{e["url"]}">{html.escape(fm.get("card_title", fm["title"]))}</a></h3>'
            f'<p>{inline(fm.get("summary", ""))}</p>'
            f'<p class="edition-files"><strong>{html.escape(str(fm.get("files", "")))}</strong> files shared</p>'
            f'<a class="text-link" href="{e["url"]}">more about {fm["year"]} <span aria-hidden="true">→</span></a>'
            "</article>"
        )
    return f'<div class="edition-grid">{"".join(cards)}</div>'


PALETTE = [
    ("Frost White", "#FFFFFF", "255 255 255", "0 0 0 0", "Primary"),
    ("Fresh Green", "#339966", "51 153 102", "79 17 77 3", "Primary"),
    ("Charcoal Black", "#404040", "64 64 64", "68 61 60 47", "Secondary"),
    ("Velvet Red", "#C11F36", "193 31 54", "17 100 83 7", "Tertiary"),
]
LOGOS = [   # the yearless versions this site uses; each links to the file on Commons it was made from
    ("WLEBD_Logomark.svg", "The logomark", "Wiki_Loves_Earth_Bangladesh_Logo.svg", "58 to 144 px. For small places where the full logo can't fit."),
    ("WLEBD_H_Logo.svg", "The full logo, horizontal", "WLEBD2025_H_Logo.svg", "At least 128 px wide."),
    ("WLEBD_V_Logo.svg", "The full logo, vertical", "WLEBD2025_V_Logo.svg", "At least 243 px tall."),
]
ART = [("trees-right", "A mango tree and its foliage"), ("hills-left", "Hills and pines"), ("bird-red", "A bird whose wings are branches"), ("ridge-red", "Two ridges and the tree between them")]


def brand_block(name: str) -> str:
    """Pieces of the brand page: images, Commons figures, the palette, the type and the logo set."""
    if name.startswith("img "):
        src, alt, cls = ([s.strip() for s in name[4:].split("|")] + ["", ""])[:3]
        return f'<figure class="brand-img {html.escape(cls)}"><img src="{html.escape(src)}" alt="{html.escape(alt)}" loading="lazy"></figure>'
    if name.startswith("commons "):
        file, caption, author = [s.strip() for s in name[8:].split("|")]
        place(file, False)
        page = commons_page(file)
        return (f'<figure class="story-figure"><a href="{page}" rel="noopener"><img src="{commons_img(file, 960)}" alt="{html.escape(caption)}" loading="lazy"></a>'
                f'<figcaption>{inline(caption)}<span class="credit">{html.escape(author)}, <a href="{page}" rel="noopener">CC BY-SA 4.0</a>, via Wikimedia Commons</span></figcaption></figure>')
    if name == "palette":
        sw = "".join(
            f'<div class="swatch{" swatch-light" if hx == "#FFFFFF" else ""}" style="--sw:{hx}"><p class="swatch-role">{role}</p>'
            f'<p class="swatch-name">{n}</p><dl><dt>HEX</dt><dd>{hx}</dd><dt>RGB</dt><dd>{rgb}</dd><dt>CMYK</dt><dd>{cmyk}</dd></dl></div>'
            for n, hx, rgb, cmyk, role in PALETTE)
        return f'<div class="palette">{sw}</div>'
    if name == "type":
        return ('<div class="type-specimen">'
                '<div class="type-card"><p class="type-label">Main font, body and headings</p><p class="type-big">General Sans</p>'
                '<p class="type-sample"><span class="w400">Regular</span> for body text, where nothing should shout.</p>'
                '<p class="type-sample"><span class="w600">Semibold</span> for headings and the words that matter.</p>'
                '<p class="type-note">Set tight, at about −50/1000 em. If General Sans isn\'t at hand, DM Sans stands in.</p></div>'
                '<div class="type-card type-card-green"><p class="type-label">Complementary font</p><p class="type-script">Great Vibes</p>'
                '<p class="type-sample">For moments of celebration and joy, when the main font can\'t carry the feeling the design deserves. '
                'Normal spacing, so nobody has to break a sweat over it.</p></div></div>')
    if name == "logos":
        cards = "".join(
            f'<figure class="logo-card"><a href="{COMMONS}File:{quote(c)}" rel="noopener"><img src="/assets/img/logo/{f}" alt="{html.escape(t)}" loading="lazy"></a>'
            f'<figcaption><strong>{html.escape(t)}</strong>{html.escape(d)}</figcaption></figure>'
            for f, t, c, d in LOGOS)
        return f'<div class="logo-set">{cards}</div>'
    if name == "art":
        cards = "".join(
            f'<figure class="art-card"><img src="/assets/img/art/{f}.svg" alt="" loading="lazy"><figcaption>{html.escape(c)}</figcaption></figure>'
            for f, c in ART)
        return f'<div class="art-set">{cards}</div>'
    return ""


def render_blocks(blocks: list[dict], ctx: dict) -> str:
    out: list[str] = []
    i = 0
    while i < len(blocks):
        b = blocks[i]
        t = b["t"]
        nxt = blocks[i + 1]["t"] if i + 1 < len(blocks) else None
        if t == "p" and re.fullmatch(r"\*[^*]+\*", b["text"]):
            prev = blocks[i - 1]["t"] if i > 0 else None
            if nxt in ("h1", "h2", "h3") and prev not in ("h1", "h2", "h3") and is_eyebrow(b):
                out.append(f'<p class="eyebrow">{html.escape(b["text"].strip("*"))}</p>')
            else:
                out.append(f'<p class="note">{inline(b["text"].strip("*"))}</p>')
        elif t == "p":
            out.append(f"<p>{inline(b['text'])}</p>")
        elif t in ("h1", "h2", "h3"):
            out.append(heading(int(t[1]), b["text"]))
        elif t == "action":
            group = []
            while i < len(blocks) and blocks[i]["t"] == "action":
                group.append(render_action(blocks[i]))
                i += 1
            out.append(f'<div class="actions">{"".join(group)}</div>')
            continue
        elif t == "badge":
            out.append(f'<a class="hero-badge" href="{html.escape(b["url"])}">{inline(b["text"])}</a>')
        elif t == "callout":
            out.append(f'<p class="callout">{inline(b["text"])}</p>')
        elif t == "table":
            rows = b["rows"]
            if rows and all(len(r) == 2 and STAT_RE.match(r[0] + " ") for r in rows):
                out.append(stat_items([(STAT_RE.match(r[0]).group(1), r[1]) for r in rows]))
            else:
                head, *body = rows
                th = "".join(f'<th scope="col">{inline(c)}</th>' for c in head)
                tb = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body)
                out.append(f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>')
        elif t == "list":
            items = b["items"]
            if all(STAT_RE.match(it) for it in items):
                out.append(stat_items([STAT_RE.match(it).groups() for it in items]))
            else:
                out.append("<ul>" + "".join(f"<li>{inline(it)}</li>" for it in items) + "</ul>")
        elif t == "olist":
            out.append('<ol class="steps">' + "".join(f"<li>{inline(it)}</li>" for it in b["items"]) + "</ol>")
        elif t == "directive":
            name = b["name"]
            if name == "editions":
                out.append(edition_cards(ctx["editions"]))
            elif name == "editions text":
                out.append(edition_cards(ctx["editions"], with_photos=False))
            elif name == "world slider":
                out.append(slider(ctx))
            elif name.startswith("mosaic"):
                out.append(mosaic(ctx, name.split(None, 1)[1] if " " in name else "all"))
            elif name.startswith("world"):
                out.append(world(ctx, name.split(None, 1)[1] if " " in name else "all"))
            elif name.startswith("national"):
                year = int(name.split()[1])
                ed = next(e for e in ctx["editions"] if int(e["fm"]["year"]) == year)
                out.append(winners_collage(ed["fm"]["winners"]))
            elif name.startswith(("img ", "commons ")) or name in ("palette", "type", "logos", "art"):
                out.append(brand_block(name))
            elif name.startswith("gallery"):
                key = name.split(None, 1)[1] if " " in name else "gallery"
                items = ctx["fm"].get(key) or []
                out.append(winners_collage(items) if key == "winners" else gallery(items))
        i += 1
    return "\n".join(out)


def render_section_body(blocks: list[dict], ctx: dict) -> str:
    """Inside a section, two or more h3 groups become a grid of cards."""
    h3s = [k for k, b in enumerate(blocks) if b["t"] == "h3"]
    if len(h3s) < 2:
        return render_blocks(blocks, ctx)
    head = render_blocks(blocks[: h3s[0]], ctx)
    cards = []
    for n, start in enumerate(h3s):
        end = h3s[n + 1] if n + 1 < len(h3s) else len(blocks)
        cards.append(f'<article class="card">{heading(3, blocks[start]["text"])}{render_blocks(blocks[start + 1:end], ctx)}</article>')
    return f'{head}<div class="card-grid">{"".join(cards)}</div>'


HERO_SECONDS = 3.5   # time each photo is on screen, crossfade included


def hero_slideshow(files: list[str], ctx: dict) -> str:
    """Hero slideshow of hand-picked colourful entries. slider.js runs it: it shows a photo only
    once that photo has fully loaded, so there is never an empty frame. Without JavaScript the
    first photo stays on screen. Each slide credits its author."""
    by_file = {p["file"]: p for p in ctx["gallery"]["photos"] + ctx["gallery"].get("more", []) + ctx["gallery"].get("hero", [])}
    slides = []
    for k, f in enumerate(files):
        p = by_file[f]
        place(f, f in ctx["winner_files"])
        page = commons_page(f)
        src, srcset = commons_img(f, 1280), f"{commons_img(f, 1280)} 1280w, {commons_img(f, 1920)} 1920w"
        # Only the first photo loads with the page; the script fetches the others in order.
        attrs = (f'src="{src}" srcset="{srcset}" fetchpriority="high"' if k == 0
                 else f'data-src="{src}" data-srcset="{srcset}"')
        focus = ' style="object-position:50% 30%"' if p["h"] > p["w"] else ""   # tall photos: keep the faces
        slides.append(
            f'<figure class="hero-slide{" is-on" if k == 0 else ""}">'
            f'<img {attrs} sizes="100vw" alt="{html.escape(p["title"])}" width="1280" height="{round(1280 * p["h"] / p["w"])}"{focus}>'
            f'<figcaption><a href="{page}" rel="noopener">{html.escape(p["title"])}</a>'
            f'<span>{html.escape(p["author"])}, CC BY-SA 4.0</span></figcaption></figure>'
        )
    return (
        f'<div class="hero-slides" data-seconds="{HERO_SECONDS}" aria-label="Photos from Wiki Loves Earth Bangladesh 2024">'
        f'{"".join(slides)}</div>'
    )


def hero_art(fm: dict, ctx: dict) -> str:
    if fm.get("hero") == "home":
        return hero_slideshow(fm.get("hero_slides") or [], ctx)
    if fm.get("hero_img"):
        return f'<img class="hero-logo" src="{html.escape(fm["hero_img"])}" alt="{html.escape(fm.get("hero_img_alt", ""))}" width="437" height="571">'
    if fm.get("hero_photo"):
        return photo(fm["hero_photo"], 0)
    return ""


def fill(md: str, ctx: dict) -> str:
    """Replace {{countries 2025}}, {{entries 2025}} and {{bangladesh 2025}} with figures from data/world.yml."""
    seasons = ctx["world"]["seasons"]

    def figure(m: re.Match) -> str:
        key, year = m.group(1), int(m.group(2))
        return f"{seasons[year][key]:,}"

    return re.sub(r"\{\{(countries|entries|bangladesh|rank) (\d{4})\}\}", figure, md)


def render_page(fm: dict, md: str, ctx: dict) -> str:
    blocks = parse_blocks(fill(md, ctx))
    first_h2 = next((k for k, b in enumerate(blocks) if b["t"] == "h2"), len(blocks))
    hero_blocks, rest = blocks[:first_h2], blocks[first_h2:]
    if hero_blocks and rest and is_eyebrow(hero_blocks[-1]):   # an eyebrow just before the first h2 belongs to that section
        rest.insert(0, hero_blocks.pop())
    art = hero_art(fm, ctx)
    kind = {"home": " hero-home"}.get(fm.get("hero"), "")
    hero_text = render_blocks(hero_blocks, ctx)
    if kind == " hero-home":
        hero_text = re.sub(r'<h1>([^<]+?)\s*<span class="kw">', r'<h1><span class="h1-lead">\1</span> <span class="kw">', hero_text, count=1)
    grid = " hero-grid" if art else ""
    parts = [
        f'<section class="hero{kind}"><div class="container{grid}">'
        f'<div class="hero-text">{hero_text}</div>'
        + (f'<div class="hero-art">{art}</div>' if art else "")
        + "</div></section>"
    ]
    sections: list[list[dict]] = []
    for b in rest:
        if b["t"] == "h2" or not sections:
            if sections and sections[-1] and is_eyebrow(sections[-1][-1]):
                sections.append([sections[-1].pop(), b])
            else:
                sections.append([b])
        else:
            sections[-1].append(b)
    for sec in (s for s in sections if s):
        h2 = next((b for b in sec if b["t"] == "h2"), None)
        cls = f" section-{h2['cls']}" if h2 and h2.get("cls") else ""
        parts.append(f'<section class="section{cls}"><div class="container">{render_section_body(sec, ctx)}</div></section>')
    return "\n".join(parts)


# ---------- site ----------

def read(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, flags=re.S)
    return (yaml.safe_load(m.group(1)) or {}, m.group(2)) if m else ({}, text)


def url_for(path: Path) -> str:
    rel = path.relative_to(CONTENT).with_suffix("")
    parts = [p for p in rel.parts if p != "index"]
    return "/" + "".join(f"{p}/" for p in parts)


def out_path(url: str) -> Path:
    return ROOT / url.strip("/") / "index.html" if url != "/" else ROOT / "index.html"


def nav_html(url: str, links: list = NAV) -> str:
    items = []
    for label, href in links:
        current = url == href or (href != "/" and url.startswith(href))
        aria = ' aria-current="page"' if current else ""
        items.append(f'<li><a href="{href}"{aria}>{label}</a></li>')
    return "".join(items)


def check_repeats(winner_files: set[str]) -> None:
    """Stop the build if a non-winning photo is used twice, or repeats a winner."""
    from collections import defaultdict
    where: dict[str, list[str]] = defaultdict(list)
    for file, winner, url in PLACED:
        if not winner:
            where[file].append(url)
    problems = [f"  {f}: {', '.join(urls)}" + (" (also a winner)" if f in winner_files else "")
                for f, urls in where.items() if len(urls) > 1 or f in winner_files]
    if problems:
        raise SystemExit("Photos used more than once:\n" + "\n".join(problems))
    print(f"photos: {len(where)} non-winning photos, each used once")


def main() -> None:
    template = TEMPLATE.read_text(encoding="utf-8")
    pages = []
    for path in sorted(CONTENT.rglob("*.md")):
        if path.name == "README.md":
            continue
        fm, md = read(path)
        pages.append({"path": path, "fm": fm, "md": md, "url": url_for(path)})
    world_data = yaml.safe_load((ROOT / "data" / "world.yml").read_text(encoding="utf-8"))
    gallery_data = yaml.safe_load((ROOT / "data" / "gallery.yml").read_text(encoding="utf-8"))
    SIZES.update(yaml.safe_load((ROOT / "data" / "sizes.yml").read_text(encoding="utf-8")))
    editions = sorted((p for p in pages if p["fm"].get("year")), key=lambda p: -int(p["fm"]["year"]))
    winner_files = {m["file"] for m in world_data["media"]} | {w["file"] for p in pages for w in p["fm"].get("winners", [])}
    for p in pages:
        fm = p["fm"]
        PAGE["url"] = p["url"]
        ctx = {"editions": editions, "fm": fm, "world": world_data, "gallery": gallery_data, "winner_files": winner_files}
        title = fm["title"] if p["url"] == "/" else f'{fm["title"]} · Wiki Loves Earth Bangladesh'
        page = (
            template.replace("{{title}}", html.escape(title))
            .replace("{{description}}", html.escape(fill(fm.get("description", ""), ctx)))
            .replace("{{canonical}}", SITE_URL + p["url"])
            .replace("{{licence}}", LICENCE_URL)
            .replace("{{v}}", ASSET_VERSION)
            .replace("{{footer_nav}}", nav_html(p["url"], FOOTER_NAV))
            .replace("{{nav}}", nav_html(p["url"]))
            .replace("{{body}}", render_page(fm, p["md"], ctx))
        )
        dest = out_path(p["url"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page, encoding="utf-8", newline="\n")
        print("wrote", dest.relative_to(ROOT))
    # No once-only rule on this site: a photo may appear on several pages (unlike the WLF site).
    urls = "".join(f"<url><loc>{SITE_URL}{p['url']}</loc></url>" for p in pages)
    (ROOT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n',
        encoding="utf-8",
    )
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
    print("wrote sitemap.xml, robots.txt")


if __name__ == "__main__":
    main()
