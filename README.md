# yanglan2004.github.io

Personal academic homepage. Static, no framework, no CI.

Markdown in, static HTML out: `build.py` renders `site.yaml` + `content/` + `posts/`
through Jinja templates into `docs/`, which GitHub Pages serves directly.
The only dependencies are `markdown`, `pyyaml` and `jinja2`.

## Everyday commands

```bash
PY=/opt/homebrew/Caskroom/miniforge/base/envs/photonics/bin/python
$PY build.py --serve      # build, then preview at http://localhost:8000
$PY build.py              # build only
```

## Layout

| Path         | What it holds                                                                 |
| ------------ | ----------------------------------------------------------------------------- |
| `site.yaml`  | identity, links, navigation, and the **News / Publications / Talks / Awards** data |
| `content/`   | pages: `index.md` (About), `cv.md`; `publications.md` / `talks.md` / `awards.md` / `blog.md` hold only each page's intro |
| `posts/`     | blog posts, named `YYYY-MM-DD-slug.md`                                        |
| `assets/`    | stylesheet, images, favicon, CV PDF — copied verbatim to `docs/assets/`        |
| `templates/` | Jinja templates; `_sections.html` holds the macros shared by the home page and the standalone pages |
| `static/`    | copied verbatim to the **site root** (search-engine verification files, etc.)  |
| `docs/`      | **generated — do not edit**; deleted and rebuilt on every run                  |

## Adding a blog post

Create `posts/2026-09-01-my-post.md`:

```markdown
---
title: "Post title"
summary: "One-line summary shown in the post list"
tags: [modulator, simulation]
math: true      # loads MathJax; only needed for equations
draft: true     # keeps the post unpublished while you write
---

Body text. Supports `$V_\pi$` inline maths, $$...$$ display maths, fenced code
blocks with highlighting, tables, and images (put them in assets/ and reference
them as /assets/figure.png).
```

## Adding a paper, talk, award, or news item

All of it lives in `site.yaml` and is grouped by `year`, newest first:

| To add     | Edit             | Notes                                                                  |
| ---------- | ---------------- | ---------------------------------------------------------------------- |
| a paper    | `publications:`  | wrap your own name in `**...**` to bold it; `type:` is journal / conference / preprint / post-deadline |
| a talk     | `talks:`         | `type:` is invited / contributed / poster; invited is highlighted        |
| an award   | `awards:`        | `note:` and `url:` are optional                                         |
| a news item| `news:`          | `text:` accepts Markdown; anything past `news_limit` collapses into "Earlier news" |

Entries whose `url` is empty are not rendered, so placeholders can sit in the file.
To drop a page from the navigation, remove its line from `nav:` — the page is still
built, it just stops being linked.

## Deployment

GitHub Pages serves the `docs/` folder on `main`
(Settings → Pages → Deploy from a branch → `main` → `/docs`).

To publish an update:

```bash
PY=/opt/homebrew/Caskroom/miniforge/base/envs/photonics/bin/python
$PY build.py && git add -A && git commit -m "Update" && git push
```

`docs/` is committed on purpose — GitHub Pages serves it as-is, so it must not be
added to `.gitignore`.
