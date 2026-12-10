# Writing content

Each Markdown file becomes a page: `content/brand.md` becomes `/brand/`, `content/2024.md` becomes `/2024/`.

- Front matter: `title`, `description` and, optionally, `hero: home` (the logo hero) or `hero_photo:` (a Commons photo beside the hero text).
- An edition page also has `year`, `files`, `card_title` and `summary`; these fill the edition cards (`::editions`).
- `_word_` in a heading turns it green (white and underlined in a coloured band).
- An italic lowercase line just before a heading is an eyebrow, set in Great Vibes: `*chapter one*`.
- Any other italic-only line is a small note.
- `[[Button text]](url)` on its own line is a button; `[text →](url)` is a text link.
- `> **Callout:** ...` is a highlighted box.
- `## Heading {.green}` or `{.charcoal}` makes a coloured band.
- Two or more `###` headings in a section become cards.
- A list or table of `**number** label` lines becomes stat boxes.
- A numbered list becomes numbered steps.
- `::gallery` shows the photos listed under `gallery:` in the front matter; `::gallery winners` shows those under `winners:`. Each photo needs `file` (its name on Commons), `title`, `author` and, optionally, `award`.
- International and regional prizes live in `data/world.yml`. `::world slider` shows every prize as a sliding gallery (featured first, in the file's order), `::world spotlight` the featured entries as a grid, `::world people` the prize-winning contributors, `::world 2025` one year's prizes (add `titled` for a year heading), and `::world mentions` the honourable mentions. Add new results there each year and every page picks them up.
- `::mosaic featured`, `::mosaic quality` or `::mosaic all` shows photos from `data/gallery.yml` as a masonry gallery.
- `{{countries 2025}}`, `{{entries 2025}}` and `{{bangladesh 2025}}` in any text are replaced with that year's figures from `data/world.yml`.
- `hero: home` with `hero_slides:` (a list of file names from `data/gallery.yml`) shows an auto-playing photo slideshow beside the hero text. It runs in CSS, 5 seconds a photo, and holds still for visitors who prefer reduced motion.
- `::national 2024` shows the national winners listed under `winners:` in `content/2024.md`.
- Brand page pieces: `::palette`, `::type`, `::logos`, `::art`, `::img path | alt | class` and `::commons File name.jpg | caption | author`.
- `hero_img:` in the front matter puts a local image (such as a logo) beside the hero text.
