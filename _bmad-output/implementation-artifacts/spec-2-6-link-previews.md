---
title: 'Story 2.6 · Link previews and search'
type: 'feature'
created: '2026-12-01'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '15d27d6c2d1d07944909f87acc9b6ace01e53950'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A link to the portfolio pasted into LinkedIn, Slack or email shows no preview: no description, no image, no favicon. `/next` is also titled "The Fab Line" instead of Sneha's name.

**Approach:** `Base.astro` gets an opt-in `seo` prop that renders the title, description, canonical, Open Graph, Twitter and favicon tags. `/next` passes it now. `/` (legacy) doesn't pass it until the 3.11 cutover, so its output stays byte-identical. A new `tools/images.py` produces the OG image and the favicons from the D1 illustration.

## Boundaries & Constraints

**Always:**
- **`/next` head:**
  - `<title>` = `profile.pageTitle` ("Sneha Islam — Nanotechnology Engineering · Software & AI").
  - `<meta name="description">` from a new `profile.metaDescription: { text, source }` (the strict `claim` schema), ≤155 characters, which a test enforces. Draft text (140 chars): "Nanotechnology Engineering student at the University of Waterloo who shipped production AI on Azure. Open to an 8-month co-op, Jan–Aug 2027." (sources: inv §5.1 + §18 D4).
  - `<link rel="canonical" href="https://snehaislam.vercel.app/">`. `noindex` stays.
  - `og:type` website, `og:site_name`, `og:title`, `og:description`, `og:url`, `og:image`, `og:image:width` 1200, `og:image:height` 630, `og:image:alt`.
  - `twitter:card` `summary_large_image`, `twitter:title`, `twitter:description`, `twitter:image`, `twitter:image:alt`.
  - Favicons: `<link rel="icon" href="/favicon.png" sizes="32x32" type="image/png">` and `<link rel="apple-touch-icon" href="/apple-touch-icon.png">`.
- Every URL in those tags is absolute `https://snehaislam.vercel.app/…`, built from `site` in `astro.config.mjs`.
- Title and description strings come from content (AD-2). The image alt reuses `profile.portraitAlt`.
- **`tools/images.py`:** Pillow, the single documented dependency (AD-12).
  - It takes `--source` (default `public/assets/character/sneha-scene.webp`; the 1086×1448 original isn't committed, so Sneha can pass it locally for a sharper result).
  - It writes `public/og/sneha-og.jpg`: exactly 1200×630, a crop centred on her face and shoulders, no text, ≤150 KB (it lowers the JPEG quality until it fits).
  - It also writes `public/favicon.png` (32×32), `public/apple-touch-icon.png` (180×180) and `public/favicon.ico` (16/32, which browsers request on `/` too), all square face crops.
  - Run it once and commit its outputs. CI never needs Pillow.
- **`tools/check_dist.py` (stdlib only):** for `next/index.html`, assert every tag above is present with absolute `https://snehaislam.vercel.app` URLs. Assert the OG image file exists in `dist/og/`, is a JPEG of 1200×630 (read from the SOF header) and is ≤150 KB. Assert the favicon files exist. `/` parity is unchanged.

**Never:**
- Change `/`'s built HTML: no prop, no new tags.
- Bake text into the OG image, or use any image other than the D1 illustration.
- Make third-party requests, or remove `noindex` from `/next` (that happens at cutover).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Build | `npm run build` | `/next` has every tag; `/` is byte-identical to before | `check_dist` fails naming the missing tag |
| Description too long | `metaDescription.text` > 155 chars | Vitest fails | — |
| OG image too big or wrong size | the JPEG is >150 KB or not 1200×630 | `check_dist` fails | `images.py` exits non-zero if it can't reach ≤150 KB at quality ≥60 |
| Bad source | `--source` missing, or smaller than 600 px wide | `images.py` exits 1 with a clear message | no files written |

</frozen-after-approval>

## Code Map

- `src/layouts/Base.astro` -- add the optional `seo?: { title, description, canonical, image: { url, width, height, alt }, siteName }`. Render the tags in `<head>` only when it is set. The `title` prop stays for `/`.
- `src/layouts/Game.astro` -- pass the `seo` prop through.
- `src/pages/next.astro` -- `title={profile.pageTitle}`. Build `seo` from `profile` + `Astro.site`.
- `astro.config.mjs` -- add `site: 'https://snehaislam.vercel.app'` (it changes no output by itself).
- `src/content/schemas.ts` (`profileSchema`, line 44) + `src/content/profile.json` -- add `metaDescription: claim`.
- `src/content/content.test.ts` -- a ≤155-character test.
- `tools/fact_audit.py` -- nothing to change: it already scans every string in the content JSON.
- `tools/check_dist.py` (`check_next_page`, line 239; `main`) + `tools/test_check_dist.py` -- a new `check_seo(html, dist)` rule with tests (missing tag, relative URL, wrong JPEG size).
- `tools/images.py` + `tools/test_images.py` -- new. The test uses `unittest.skipUnless(PIL)` so CI passes without Pillow, and covers crop size, the ≤150 KB loop and a bad source.
- `README.md` -- one line on regenerating the images (`pip install pillow; python tools/images.py`).
- Don't touch: `src/pages/index.astro`, `legacy/`, `src/lib/legacy.ts`.

## Tasks & Acceptance

**Execution:**
- [x] `tools/images.py`, `tools/test_images.py` -- write and run them, and commit the outputs to `public/og/` and `public/` -- the image producer (AD-12).
- [x] `src/content/schemas.ts`, `profile.json`, `content.test.ts` -- add `metaDescription` and the length test.
- [x] `astro.config.mjs`, `Base.astro`, `Game.astro`, `next.astro` -- the opt-in `seo` tags.
- [x] `tools/check_dist.py`, `tools/test_check_dist.py` -- the SEO and OG-image rule.
- [x] `README.md` -- the image regeneration note.

**Acceptance Criteria:**
- Given the build, when `dist/next/index.html` is read, then it has every tag listed above with absolute URLs and declared image dimensions, and `dist/index.html` passes the unchanged legacy parity check.
- Given `public/og/sneha-og.jpg`, when it is opened, then it is 1200×630, ≤150 KB, recognisably Sneha's face from the illustration, and has no text.
- Given `python tools/fact_audit.py`, when it runs, then it passes, including on `metaDescription`.
- Given the full gate (HANDOFF §5), when it runs, then everything passes. `/next` LCP stays <2 s.

## Implementation Notes

- Favicon `<link>`s keep the site-relative hrefs written in Boundaries (`/favicon.png`, `/apple-touch-icon.png`); the absolute-URL rule is applied to canonical, `og:url`, `og:image` and `twitter:image`. Relative favicons also load on Preview deploys.
- `seo` is built by `buildSeo()` in `src/lib/seo.ts` (unit-tested in `seo.test.ts`); `og:site_name` is `profile.name`. It throws if `site` is unset.
- `images.py` crops by fractions of the source (face centre 0.49/0.415, OG band centred at y=0.45, full width), so the 1086x1448 original gives the same framing. Current outputs from the committed 900x1200 scene: OG 133.9 KB at quality 90.
- `check_dist.py` also asserts `dist/index.html` has no description/OG/Twitter/canonical/apple-touch-icon tags (`check_no_seo`). `ui.gameTitle` is now unused but left in `ui.json` (strict schema).

## Spec Change Log

## Review Triage Log

| Layer | Finding | Verdict → route | Evidence |
|---|---|---|---|
| verification-gap / blind-hunter | Favicon files are only checked for existence; a wrong-size or non-PNG/ICO file passes CI (test_images.py is skipped without Pillow) | medium → patch | Pre-verified: the fixture writes `b"x"` for all three and passes. Fix: PNG IHDR size and ICO header checks in `check_seo`. |
| blind-hunter | canonical and og:url on `/next` point at `/`, which has no OG tags yet, so a shared `/next` link may preview poorly | low → reject | The frozen intent sets canonical `https://snehaislam.vercel.app/` (from the epics AC); `/next` is noindex and not shared before the 3.11 cutover, when `/` gets the tags. The fix would edit the spec. |
| blind-hunter / edge-case-hunter | `public/favicon.ico` gives legacy `/` a favicon, despite "unchanged" | false | The intent says the .ico is "requested on `/` too" on purpose; "unchanged" refers to `/`'s HTML, which stays byte-identical (parity check). |
| blind-hunter | Nothing detects drift between the committed images and `images.py`; Pillow is unpinned | low → reject | Only a developer editing the crop constants without rerunning would hit it; check_dist already pins the shipped sizes. |
| blind-hunter | Several `check_seo` branches have no test (description/title/url/image mismatches, duplicates, empty content) | low → reject | Built markup comes from one `buildSeo` object, so the branches are defensive; no realistic path to them. |
| blind-hunter | The 155-character limit is in a test, not the schema | low → reject | `content.test.ts` and check_dist both fail CI on an over-long description; no shipped harm. |
| blind-hunter | SITE is hardcoded in config, check_dist and tests; Preview og:image points at production | low → reject | Intended: absolute production URLs per the frozen intent; the Preview fetch is a manual check after merge. |
| blind-hunter / edge-case-hunter | `ui.gameTitle` is no longer used | low → reject | No named harm (the strict schema just keeps a string); "The Fab Line" title is expected back in Epic 3 screens. |
| blind-hunter / edge-case-hunter | `<title>` regex takes the first match anywhere / with attributes | false | `<head>` precedes `<body>`, so the first `<title>` is always the head's; Astro renders it without attributes. |
| blind-hunter / edge-case-hunter | `jpeg_size` doesn't treat EOI as a terminator | false | A malformed JPEG returns `None` → check_dist reports "not a JPEG"; no wrong pass. |
| blind-hunter | 16 px ICO layer from the 32 px crop; no og:image:type / og:locale | low → reject | Optional tags; cosmetic. |
| blind-hunter / edge-case-hunter | `images.py` can leave a partial set if a write fails midway | low → reject | Needs a disk/permission failure during a manual one-off run; rerunning fixes it. |
| edge-case-hunter | og:image with a query string, `..` segments, or mixed-case meta keys break check_seo | false | `buildSeo` emits only `/og/sneha-og.jpg` and Astro lowercases attributes; unreachable. |
| edge-case-hunter | A 600×1 or alpha-channel source makes garbage or black areas | low → reject | The only sources are the D1 illustration (WebP scene or PNG original), not transparent or degenerate. |
| edge-case-hunter | A `site` with a path base breaks absolute URLs | false | `site` is the bare origin `https://snehaislam.vercel.app`; no base path is configured. |

## Verification

**Commands (PowerShell):**
- `npm run check; npm test; npm run build` -- expected: exit 0
- `python -m unittest discover -s tools -p "test_*.py"; python tools/check_dist.py; python tools/fact_audit.py` -- expected: exit 0
- the full gate from `_bmad-output/HANDOFF.md` §5 -- expected: all pass

**Manual checks:**
- Look at `public/og/sneha-og.jpg`: her face is centred and nothing important is cut off.
- After merge: paste the Vercel Preview URL of `/og/sneha-og.jpg` into a browser (it loads), and the `/next` link into opengraph.xyz.
