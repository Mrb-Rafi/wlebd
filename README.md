# Wiki Loves Earth Bangladesh website

The record of Wiki Loves Earth Bangladesh 2024, the one edition organised by Project Korikath with institutional backing from Korikath Knowledge, and of the brand Project Korikath made in 2025. Project Korikath no longer organises the contest. Built to the [WLEBD 2025 brand guidelines](https://commons.wikimedia.org/wiki/File:Wiki_Loves_Earth_Bangladesh_2025_(WLEBD25)_Brand_Guidelines.pdf). Meant for https://wlebd.korikath.org.

All content is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Photos are loaded from Wikimedia Commons and credited to their authors.

## How it works

The same set-up as the Wiki Loves Folklore Bangladesh site: pages are written in Markdown in `content/` and turned into plain HTML by one Python script. `assets/js/slider.js` runs the home slideshow and the prize slider; without it the slider still scrolls sideways.

| Path | What it holds |
|---|---|
| `content/` | The page text, one Markdown file per page. Conventions are in `content/README.md`. |
| `content/2024.md` | The 2024 edition, including the national winners (`winners:`), which the home slideshow and the Winners page also use. |
| `content/brand.md` | The brand story. |
| `templates/base.html` | The shared page: head, header, footer and licence notice. |
| `assets/css/site.css` | Brand tokens (colour, type) and every component style. |
| `assets/img/logo/` | The WLEBD logos without a year: the logomark as on Commons, and the horizontal and vertical logos with only the "2025" digits removed and the line re-centred (made from WLEBD2025_H_Logo.svg and WLEBD2025_V_Logo.svg). Plus the Korikath Knowledge mark. |
| `assets/img/art/` | Line art cut from the brand guidelines (pages 1 and 5). |
| `data/world.yml` | The international prizes won from Bangladesh in 2024, and the 2024 country and entry counts. |
| `data/gallery.yml` | The 2024 featured picture and quality images (home and Gallery collages), and the photos of the home slideshow. |
| `data/sizes.yml` | Pixel sizes of the prize-winning files, for the collages. |
| `tools/build.py` | Builds the site. |
| `index.html`, `winners/`, `gallery/`, `2024/`, `brand/`, `licence/`, `sitemap.xml`, `robots.txt` | Built output. Don't edit these by hand. |

## Brand

- Colours: Frost White `#FFFFFF` and Fresh Green `#339966` (primary), Charcoal Black `#404040` (secondary), Velvet Red `#C11F36` (tertiary). The guidelines print Frost White's hex as `#000000`, a typo for its RGB 255 255 255. Nothing outside these four is used, apart from transparent tints of them.
- Type: General Sans (Fontshare) for body and headings, Semibold for headings, set tight; DM Sans as the fallback the guidelines name; Great Vibes for eyebrows and footer labels.
- Graphics: simple green and red line art from the guidelines, at the edges of clean white pages.
- Logo: yearless everywhere on the site ("Bangladesh" without "2025"), otherwise exactly as supplied: never redrawn or recoloured. The logomark is the favicon.
- Photos: in full colour, on a clean background. A photo may appear on more than one page.

## Build

Needs Python 3 with PyYAML.

```
python tools/build.py
```

After changing `assets/css/site.css`, raise `ASSET_VERSION` in `tools/build.py` so browsers fetch the new file.

## Preview locally

```
python -m http.server 8092
```

Then open http://localhost:8092.

## Publishing

Not published yet. For GitHub Pages at https://wlebd.korikath.org (set by `CNAME`), the korikath.org DNS needs a `wlebd` CNAME record pointing to `mrb-rafi.github.io.`.
