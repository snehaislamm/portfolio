"""Post-build checks on dist/ (Python stdlib only).

Usage: python tools/check_dist.py [legacy/index.html] [dist]

1. Legacy parity for dist/index.html against the frozen legacy page:
   - every <link> in the legacy <head> (the font links) is in the built <head>
   - the legacy <style> text is in the built <head>, byte-identical (line endings normalised)
   - the inline <script> text(s) in the legacy <body> match the built <body>
   - the multiset of href / src / alt / aria-label values in <body> is unchanged
     (the <Analytics /> elements are excluded; rule 2 covers them)
   - no extra <link> or <style> is gained in the built <head>
2. Analytics, on dist/index.html and dist/next/index.html:
   - exactly one <vercel-analytics> element and exactly one /_astro module <script> right after it
     (other /_astro module scripts, e.g. React islands, are left alone)
   - no hand-written snippet left: no "window.va" and no "_vercel/insights"
3. /next styles (Story 2.1), on dist/next/index.html and the /_astro/*.css it links (plus any head <style>):
   - no fonts.googleapis.com / fonts.gstatic.com anywhere
   - at least one linked /_astro/*.css stylesheet, and every linked one exists in dist
   - the CSS references self-hosted .woff2 fonts under /_astro/ and defines --color-coal (tokens loaded)
   - the CSS defines a .sr-only rule (the shared new-tab notice relies on it)
4. /next page structure (Story 2.2), on dist/next/index.html:
   - #glance has a data-next naming an element id that exists (the target ▶ Start and the keys advance to)
   - that target is the Character Card (Story 2.3): data-next="character", a <section id="character">
     after #glance and before #track in document order
   - exactly one <h1> on the page
   - landmarks and focus order (Story 2.5): the first focusable element in <body> is the skip link
     <a class="skip-link" href="#main">; exactly one <main>, with id="main"; #glance comes before <main>
     and #character after it; the HUD <header> sits between #glance and <main> and is server-rendered
     `inert` (hidden until the Glance Card scrolls away)
   - the islands hydrate: the HUD <header> sits inside an <astro-island client="afterpaint">, and an
     <astro-island client="afterpaint"> whose component-url names TrackController exists
5. Motion preference (Story 2.4, AD-7):
   - dist/next/index.html: <html data-motion="off"> (the no-JS default) and an inline <head> <script> that
     reads "fabline:motion" and sets data-motion, placed before every <head> stylesheet <link> and <style>
     (so it runs before first paint)
   - exactly one such script, and it is classic (no src; no type, empty, or text/javascript), not a module
   - dist/index.html (legacy): neither the data-motion attribute nor the motion script
6. Link previews and search (Story 2.6), on dist/next/index.html and the files in dist:
   - a non-empty <title> equal to og:title and twitter:title; <meta name="description"> of 1-155 characters,
     equal to og:description and twitter:description; robots noindex still present (until the cutover)
   - <link rel="canonical">, og:url, og:image and twitter:image are absolute https://snehaislam.vercel.app URLs
   - og:type website, og:site_name, og:image:width 1200, og:image:height 630, og:image:alt and
     twitter:image:alt non-empty, twitter:card summary_large_image
   - <link rel="icon" href="/favicon.png" sizes="32x32" type="image/png"> and <link rel="apple-touch-icon">
   - the og:image file exists under dist/og/, is a JPEG of 1200x630 (read from its SOF header) and <=150 KB
   - dist/favicon.png is a 32x32 PNG, dist/apple-touch-icon.png a 180x180 PNG (IHDR), dist/favicon.ico an ICO
   - dist/index.html (legacy) has none of these tags (it gets them only at the Story 3.11 cutover)

Exits 0 when everything holds; exits 1 and lists every problem otherwise.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

PAGES = ("index.html", "next/index.html")
NEXT_PAGE = "next/index.html"
GOOGLE_FONTS = ("fonts.googleapis.com", "fonts.gstatic.com")
WOFF2_URL = re.compile(r"""url\(\s*['"]?/_astro/[^)'"\s]+\.woff2""")
COAL_TOKEN = re.compile(r"--color-coal\s*:")
SR_ONLY_RULE = re.compile(r"\.sr-only(?![\w-])[^{]*\{")
BODY_ATTRS = ("href", "src", "alt", "aria-label")


def eol(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


@dataclass
class Element:
    tag: str
    attrs: dict[str, str | None]
    in_body: bool
    text: str = ""


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[Element] = []
        self.in_body = False
        self.raw: Element | None = None  # open <script>/<style> collecting text
        self.ends: list[tuple[str, int]] = []  # (tag, number of elements seen) at each end tag

    def _start(self, tag: str, attrs: list[tuple[str, str | None]]) -> Element:
        if tag == "body":
            self.in_body = True
        el = Element(tag, dict(attrs), self.in_body)
        self.elements.append(el)
        return el

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        el = self._start(tag, attrs)
        if tag in ("script", "style"):
            self.raw = el

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._start(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        self.ends.append((tag, len(self.elements)))
        if self.raw is not None and tag == self.raw.tag:
            self.raw = None

    def handle_data(self, data: str) -> None:
        if self.raw is not None:
            self.raw.text += data

    # --- queries -------------------------------------------------------------
    def find(self, tag: str, *, body: bool | None = None) -> list[Element]:
        return [e for e in self.elements if e.tag == tag and (body is None or e.in_body == body)]


def parse(html: str) -> Page:
    page = Page()
    page.feed(html)
    page.close()
    return page


def is_module_astro_script(el: Element) -> bool:
    return (
        el.tag == "script"
        and el.attrs.get("type") == "module"
        and (el.attrs.get("src") or "").startswith("/_astro/")
    )


def analytics_loaders(page: Page) -> list[Element]:
    """The /_astro module scripts right after a <vercel-analytics> (what <Analytics /> renders)."""
    els = page.elements
    return [b for a, b in zip(els, els[1:]) if a.tag == "vercel-analytics" and is_module_astro_script(b)]


def analytics_elements(page: Page) -> set[int]:
    return {id(e) for e in page.find("vercel-analytics")} | {id(e) for e in analytics_loaders(page)}


def body_attr_values(page: Page) -> Counter[tuple[str, str]]:
    skip = analytics_elements(page)
    return Counter(
        (name, value)
        for el in page.elements
        if el.in_body and id(el) not in skip
        for name, value in el.attrs.items()
        if name in BODY_ATTRS and value is not None
    )


def inline_body_scripts(page: Page) -> list[str]:
    return [eol(e.text) for e in page.find("script", body=True) if "src" not in e.attrs]


def link_key(el: Element) -> tuple[tuple[str, str], ...]:
    return tuple(sorted((k, v or "") for k, v in el.attrs.items()))


def check_parity(legacy_html: str, built_html: str, name: str = "index.html") -> list[str]:
    legacy, built = parse(legacy_html), parse(built_html)
    problems: list[str] = []

    want_links = Counter(link_key(e) for e in legacy.find("link", body=False))
    got_links = Counter(link_key(e) for e in built.find("link", body=False))
    for key, n in sorted((want_links - got_links).items()):
        problems.append(f"{name}: <head> is missing legacy <link> {dict(key).get('href')!r} (x{n})")
    for key, n in sorted((got_links - want_links).items()):
        problems.append(f"{name}: <head> gained <link> {dict(key).get('href')!r} (x{n})")

    want_styles = Counter(eol(e.text) for e in legacy.find("style", body=False))
    got_styles = Counter(eol(e.text) for e in built.find("style", body=False))
    for text, n in (want_styles - got_styles).items():
        problems.append(f"{name}: <head> is missing legacy <style> {text.strip()[:40]!r} (x{n}, or its text changed)")
    for text, n in (got_styles - want_styles).items():
        problems.append(f"{name}: <head> gained <style> {text.strip()[:40]!r} (x{n})")

    want, got = inline_body_scripts(legacy), inline_body_scripts(built)
    if want != got:
        problems.append(
            f"{name}: inline <body> <script>s differ from legacy "
            f"({len(want)} expected, {len(got)} found, or their text changed)"
        )

    want_attrs, got_attrs = body_attr_values(legacy), body_attr_values(built)
    for (attr, value), n in sorted((want_attrs - got_attrs).items()):
        problems.append(f"{name}: <body> lost {attr}={value!r} (x{n})")
    for (attr, value), n in sorted((got_attrs - want_attrs).items()):
        problems.append(f"{name}: <body> gained {attr}={value!r} (x{n})")
    return problems


def check_analytics(html: str, name: str) -> list[str]:
    page = parse(html)
    problems: list[str] = []
    tags = len(page.find("vercel-analytics"))
    loaders = len(analytics_loaders(page))
    if tags != 1:
        problems.append(f"{name}: expected exactly one <vercel-analytics>, found {tags}")
    if loaders != 1:
        problems.append(f"{name}: expected exactly one /_astro module <script>, found {loaders}")
    for needle in ("window.va", "_vercel/insights"):
        if needle in html:
            problems.append(f"{name}: hand-written analytics leftover {needle!r} found")
    return problems


def linked_stylesheets(html: str) -> list[str]:
    """hrefs of the <link rel="stylesheet"> elements in <head>."""
    return [
        e.attrs.get("href") or ""
        for e in parse(html).find("link", body=False)
        if "stylesheet" in (e.attrs.get("rel") or "").split()
    ]


def check_next_styles(html: str, css: dict[str, str | None], name: str = NEXT_PAGE) -> list[str]:
    """`css` maps each linked stylesheet href to its text (None when the file is missing from dist)."""
    problems: list[str] = []
    for host in GOOGLE_FONTS:
        if host in html:
            problems.append(f"{name}: references {host}")
    astro = [href for href in linked_stylesheets(html) if href.startswith("/_astro/") and href.endswith(".css")]
    if not astro:
        problems.append(f"{name}: links no /_astro/*.css stylesheet")
    texts = [eol(e.text) for e in parse(html).find("style", body=False)]
    for href in astro:
        text = css.get(href)
        if text is None:
            problems.append(f"{name}: linked stylesheet {href} not found in dist")
            continue
        texts.append(text)
        for host in GOOGLE_FONTS:
            if host in text:
                problems.append(f"{name}: {href} references {host}")
    combined = "\n".join(texts)
    if not WOFF2_URL.search(combined):
        problems.append(f"{name}: CSS references no self-hosted /_astro/*.woff2 font")
    if not COAL_TOKEN.search(combined):
        problems.append(f"{name}: CSS does not define --color-coal (tokens not loaded)")
    if not SR_ONLY_RULE.search(combined):
        problems.append(f"{name}: CSS defines no .sr-only rule")
    return problems


def check_next_page(html: str, name: str = NEXT_PAGE) -> list[str]:
    page = parse(html)
    problems: list[str] = []
    ids = [e.attrs.get("id") for e in page.elements if e.attrs.get("id")]
    glance = [e for e in page.elements if e.attrs.get("id") == "glance"]
    target = glance[0].attrs.get("data-next") if glance else None
    if not target:
        problems.append(f"{name}: no #glance with a data-next target")
    elif target not in ids:
        problems.append(f"{name}: #glance data-next={target!r} names no element id")
    if glance and target != "character":
        problems.append(f"{name}: #glance data-next={target!r}, expected 'character'")
    order = [e.attrs.get("id") for e in page.elements]
    card = [e for e in page.elements if e.attrs.get("id") == "character"]
    if not card or card[0].tag != "section":
        problems.append(f"{name}: no <section id=\"character\">")
    elif not (glance and "track" in order and order.index("glance") < order.index("character") < order.index("track")):
        problems.append(f"{name}: #character must come after #glance and before #track")
    h1s = len(page.find("h1"))
    if h1s != 1:
        problems.append(f"{name}: expected exactly one <h1>, found {h1s}")
    problems += check_landmarks(page, name)
    return problems


FOCUSABLE_TAGS = ("button", "input", "select", "textarea", "summary", "iframe")


def is_focusable(el: Element) -> bool:
    """Sequentially focusable by default (or via tabindex >= 0); tabindex="-1" and disabled controls are not."""
    tabindex = (el.attrs.get("tabindex") or "").strip()
    if tabindex.lstrip("-").isdigit() and int(tabindex) < 0:
        return False
    if "disabled" in el.attrs and el.tag in ("button", "input", "select", "textarea"):
        return False
    if el.tag == "input" and (el.attrs.get("type") or "").lower() == "hidden":
        return False
    if el.tag == "a":
        return el.attrs.get("href") is not None
    return el.tag in FOCUSABLE_TAGS or tabindex.isdigit()


def check_landmarks(page: Page, name: str) -> list[str]:
    problems: list[str] = []
    els = page.elements
    first = next((e for e in els if e.in_body and is_focusable(e)), None)
    classes = ((first.attrs.get("class") or "").split()) if first else []
    if first is None or first.tag != "a" or "skip-link" not in classes or first.attrs.get("href") != "#main":
        found = f"<{first.tag} href={first.attrs.get('href')!r}>" if first else "nothing"
        problems.append(f'{name}: the first focusable element must be <a class="skip-link" href="#main">, found {found}')
    mains = page.find("main")
    if len(mains) != 1 or mains[0].attrs.get("id") != "main":
        problems.append(f'{name}: expected exactly one <main id="main">, found {len(mains)} <main> (ids {[m.attrs.get("id") for m in mains]})')
        return problems
    at = {id(e): i for i, e in enumerate(els)}
    main_at = at[id(mains[0])]
    glance = [e for e in els if e.attrs.get("id") == "glance"]
    card = [e for e in els if e.attrs.get("id") == "character"]
    if glance and at[id(glance[0])] > main_at:
        problems.append(f"{name}: #glance must come before <main> (outside it)")
    if card and at[id(card[0])] < main_at:
        problems.append(f"{name}: #character must be inside <main>, after it opens")
    headers = [e for e in page.find("header") if glance and at[id(glance[0])] < at[id(e)] < main_at]
    if not headers:
        problems.append(f"{name}: no HUD <header> between #glance and <main>")
    elif "inert" not in headers[0].attrs:
        problems.append(f"{name}: the HUD <header> must be server-rendered inert (hidden while the Glance Card is in view)")
    if headers:
        island = enclosing_island(page, at[id(headers[0])])
        if island is None:
            problems.append(f"{name}: the HUD <header> is not inside an <astro-island> (it would never hydrate)")
        elif island.attrs.get("client") != ISLAND_CLIENT:
            problems.append(f'{name}: the HUD island must be client="{ISLAND_CLIENT}", found {island.attrs.get("client")!r}')
    controllers = [e for e in page.find("astro-island") if "TrackController" in (e.attrs.get("component-url") or "")]
    if not controllers:
        problems.append(f"{name}: no TrackController <astro-island>")
    elif controllers[0].attrs.get("client") != ISLAND_CLIENT:
        problems.append(f'{name}: the TrackController island must be client="{ISLAND_CLIENT}", found {controllers[0].attrs.get("client")!r}')
    return problems


ISLAND_CLIENT = "afterpaint"


def enclosing_island(page: Page, index: int) -> Element | None:
    """The <astro-island> still open at element `index` (islands don't nest on /next), or None."""
    opened = [i for i, e in enumerate(page.elements[:index]) if e.tag == "astro-island"]
    if not opened:
        return None
    start = opened[-1]
    closed = any(tag == "astro-island" and start < n <= index for tag, n in page.ends)
    return None if closed else page.elements[start]


MOTION_KEY = "fabline:motion"


CLASSIC_SCRIPT_TYPES = ("", "text/javascript")


def motion_scripts(page: Page) -> list[Element]:
    """<head> scripts mentioning the stored motion preference and data-motion (any type, inline or not)."""
    return [e for e in page.find("script", body=False) if MOTION_KEY in e.text and "data-motion" in e.text]


def is_blocking_inline(el: Element) -> bool:
    """A classic inline script (no src; no type, empty, or text/javascript): runs before first paint."""
    kind = (el.attrs.get("type") or "").strip().lower()
    return "src" not in el.attrs and kind in CLASSIC_SCRIPT_TYPES


def check_motion(html: str, name: str, *, expected: bool) -> list[str]:
    page = parse(html)
    problems: list[str] = []
    roots = page.find("html")
    has_attr = bool(roots) and "data-motion" in roots[0].attrs
    scripts = motion_scripts(page)
    if not expected:
        if has_attr:
            problems.append(f"{name}: <html> must not carry data-motion (legacy page)")
        if scripts:
            problems.append(f"{name}: must not include the motion head script (legacy page)")
        return problems
    value = roots[0].attrs.get("data-motion") if roots else None
    if value != "off":
        problems.append(f'{name}: expected <html data-motion="off"> (no-JS default), found {value!r}')
    if len(scripts) > 1:
        problems.append(f"{name}: expected exactly one motion head script, found {len(scripts)}")
    blocking = [e for e in scripts if is_blocking_inline(e)]
    if not blocking:
        problems.append(
            f"{name}: no inline <head> motion script (classic, no src/type; reads {MOTION_KEY!r}, sets data-motion)"
        )
    if len(scripts) != 1 or not blocking:
        return problems
    first_script = page.elements.index(scripts[0])
    for el in page.elements[:first_script]:
        if el.in_body:
            break
        if el.tag == "style" or (el.tag == "link" and "stylesheet" in (el.attrs.get("rel") or "").split()):
            problems.append(f"{name}: the motion head script must come before every stylesheet <link> and <style>")
            break
    return problems


SITE = "https://snehaislam.vercel.app"
OG_SIZE = (1200, 630)
OG_MAX_BYTES = 150 * 1024
DESCRIPTION_MAX = 155
FAVICON_FILES = ("favicon.png", "apple-touch-icon.png", "favicon.ico")
FAVICON_PNG_SIZES = {"favicon.png": (32, 32), "apple-touch-icon.png": (180, 180)}
ICO_MAGIC = b"\x00\x00\x01\x00"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
OG_TEXT = ("og:site_name", "og:title", "og:description", "og:image:alt")
TWITTER_TEXT = ("twitter:title", "twitter:description", "twitter:image:alt")
OG_URLS = ("og:url", "og:image", "twitter:image")
OG_FIXED = {
    "og:type": "website",
    "og:image:width": str(OG_SIZE[0]),
    "og:image:height": str(OG_SIZE[1]),
    "twitter:card": "summary_large_image",
}
# JPEG start-of-frame markers (baseline, progressive, ...); C4, C8 and CC are not frames.
SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def png_size(data: bytes) -> tuple[int, int] | None:
    """(width, height) from a PNG's IHDR chunk (bytes 16-24), or None if `data` is not a PNG."""
    if len(data) < 24 or data[:8] != PNG_SIGNATURE or data[12:16] != b"IHDR":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def jpeg_size(data: bytes) -> tuple[int, int] | None:
    """(width, height) from a JPEG's SOF header, or None if `data` is not a JPEG with one."""
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker == 0xFF:  # fill byte
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:  # standalone markers
            i += 2
            continue
        length = int.from_bytes(data[i + 2 : i + 4], "big")
        if marker in SOF_MARKERS:
            if i + 9 > len(data):
                return None
            height = int.from_bytes(data[i + 5 : i + 7], "big")
            width = int.from_bytes(data[i + 7 : i + 9], "big")
            return width, height
        if marker == 0xDA or length < 2:  # start of scan before any frame, or a corrupt length
            return None
        i += 2 + length
    return None


def head_meta(page: Page) -> dict[str, list[str]]:
    """<head> <meta> content values keyed by their name= or property=."""
    out: dict[str, list[str]] = {}
    for el in page.find("meta", body=False):
        key = el.attrs.get("property") or el.attrs.get("name")
        if key:
            out.setdefault(key, []).append(el.attrs.get("content") or "")
    return out


def head_links(page: Page, rel: str) -> list[Element]:
    return [e for e in page.find("link", body=False) if rel in (e.attrs.get("rel") or "").lower().split()]


def is_site_url(value: str | None) -> bool:
    return bool(value) and (value == SITE or value.startswith(SITE + "/"))


def check_seo(html: str, dist: Path | None, name: str = NEXT_PAGE) -> list[str]:
    """Rule 6. `dist` (None in unit tests that only check markup) is where the image and favicon files live."""
    page = parse(html)
    problems: list[str] = []
    meta = head_meta(page)

    def one(key: str) -> str | None:
        values = meta.get(key, [])
        if len(values) != 1:
            problems.append(f'{name}: expected exactly one <meta> "{key}", found {len(values)}')
            return None
        if not values[0].strip():
            problems.append(f'{name}: <meta> "{key}" is empty')
        return values[0]

    # The parser collects text only for <script>/<style>, so read <title> from the HTML (entities decoded).
    title_match = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    title = unescape(title_match.group(1)).strip() if title_match else ""
    if not title:
        problems.append(f"{name}: no non-empty <title>")

    description = one("description")
    if description is not None and len(description) > DESCRIPTION_MAX:
        problems.append(f"{name}: meta description is {len(description)} characters (max {DESCRIPTION_MAX})")
    if "noindex" not in " ".join(meta.get("robots", [])):
        problems.append(f"{name}: robots noindex is missing (it stays until the cutover)")

    canon = head_links(page, "canonical")
    if len(canon) != 1:
        problems.append(f'{name}: expected exactly one <link rel="canonical">, found {len(canon)}')
    elif not is_site_url(canon[0].attrs.get("href")):
        problems.append(f"{name}: canonical href {canon[0].attrs.get('href')!r} is not an absolute {SITE} URL")

    values = {key: one(key) for key in OG_TEXT + TWITTER_TEXT + OG_URLS + tuple(OG_FIXED)}
    for key in OG_URLS:
        value = values[key]
        if value is not None and not is_site_url(value):
            problems.append(f'{name}: <meta> "{key}" {value!r} is not an absolute {SITE} URL')
    for key, want in OG_FIXED.items():
        value = values[key]
        if value is not None and value != want:
            problems.append(f'{name}: <meta> "{key}" is {value!r}, expected {want!r}')

    for key in ("og:title", "twitter:title"):
        if title and meta.get(key) and meta[key][0] != title:
            problems.append(f'{name}: <meta> "{key}" differs from <title>')
    for key in ("og:description", "twitter:description"):
        if description and meta.get(key) and meta[key][0] != description:
            problems.append(f'{name}: <meta> "{key}" differs from the meta description')
    if canon and meta.get("og:url") and meta["og:url"][0] != canon[0].attrs.get("href"):
        problems.append(f'{name}: <meta> "og:url" differs from the canonical href')
    if meta.get("og:image") and meta.get("twitter:image") and meta["og:image"][0] != meta["twitter:image"][0]:
        problems.append(f'{name}: <meta> "twitter:image" differs from og:image')

    icons = [
        e for e in head_links(page, "icon")
        if e.attrs.get("href") == "/favicon.png" and e.attrs.get("sizes") == "32x32" and e.attrs.get("type") == "image/png"
    ]
    if not icons:
        problems.append(f'{name}: no <link rel="icon" href="/favicon.png" sizes="32x32" type="image/png">')
    touch = head_links(page, "apple-touch-icon")
    if not touch or touch[0].attrs.get("href") != "/apple-touch-icon.png":
        problems.append(f'{name}: no <link rel="apple-touch-icon" href="/apple-touch-icon.png">')

    if dist is None:
        return problems
    image = meta.get("og:image", [""])[0]
    if is_site_url(image):
        rel = image[len(SITE):].lstrip("/")
        path = dist / rel
        if not rel.startswith("og/"):
            problems.append(f"{name}: og:image {image!r} is not under /og/")
        if not path.is_file():
            problems.append(f"{name}: og:image file {path} not found in dist")
        else:
            data = path.read_bytes()
            size = jpeg_size(data)
            if size is None:
                problems.append(f"{name}: og:image {path} is not a JPEG")
            elif size != OG_SIZE:
                problems.append(f"{name}: og:image {path} is {size[0]}x{size[1]}, expected {OG_SIZE[0]}x{OG_SIZE[1]}")
            if len(data) > OG_MAX_BYTES:
                problems.append(f"{name}: og:image {path} is {len(data) / 1024:.1f} KB (max {OG_MAX_BYTES // 1024} KB)")
    for fav in FAVICON_FILES:
        path = dist / fav
        if not path.is_file():
            problems.append(f"{name}: {fav} not found in dist")
            continue
        data = path.read_bytes()
        if fav in FAVICON_PNG_SIZES:
            size = png_size(data)
            want = FAVICON_PNG_SIZES[fav]
            if size is None:
                problems.append(f"{name}: {fav} is not a PNG")
            elif size != want:
                problems.append(f"{name}: {fav} is {size[0]}x{size[1]}, expected {want[0]}x{want[1]}")
        elif not data.startswith(ICO_MAGIC):
            problems.append(f"{name}: {fav} is not an ICO file")
    return problems


def check_no_seo(html: str, name: str = "index.html") -> list[str]:
    """The legacy page keeps its head until the cutover: no description, canonical, OG or Twitter tags."""
    page = parse(html)
    found = [k for k in head_meta(page) if k == "description" or k.startswith(("og:", "twitter:"))]
    found += [f"link rel={r}" for r in ("canonical", "apple-touch-icon") if head_links(page, r)]
    return [f"{name}: legacy page gained link-preview tags {found}"] if found else []


def check(legacy_html: str, pages: dict[str, str], next_css: dict[str, str | None] | None = None,
          dist: Path | None = None) -> list[str]:
    """`pages` maps a dist-relative path (see PAGES) to its HTML; `next_css` (href -> CSS text) enables rule 3;
    `dist` enables rule 6 (link previews and their image files)."""
    problems = check_parity(legacy_html, pages["index.html"]) if "index.html" in pages else []
    for name, html in pages.items():
        problems += check_analytics(html, name)
    if NEXT_PAGE in pages:
        problems += check_next_page(pages[NEXT_PAGE])
        problems += check_motion(pages[NEXT_PAGE], NEXT_PAGE, expected=True)
    if "index.html" in pages:
        problems += check_motion(pages["index.html"], "index.html", expected=False)
        problems += check_no_seo(pages["index.html"])
    if dist is not None and NEXT_PAGE in pages:
        problems += check_seo(pages[NEXT_PAGE], dist)
    if next_css is not None and NEXT_PAGE in pages:
        problems += check_next_styles(pages[NEXT_PAGE], next_css)
    return problems


def read_linked_css(html: str, dist: Path) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for href in linked_stylesheets(html):
        if href.startswith("/"):
            path = dist / href.lstrip("/")
            out[href] = path.read_text(encoding="utf-8") if path.is_file() else None
    return out


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if len(argv) > 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    legacy_path = Path(argv[1] if len(argv) > 1 else "legacy/index.html")
    dist = Path(argv[2] if len(argv) > 2 else "dist")
    paths = [legacy_path] + [dist / p for p in PAGES]
    missing = [p for p in paths if not p.is_file()]
    if missing:
        for p in missing:
            print(f"error: {p} not found", file=sys.stderr)
        return 2
    pages = {p: (dist / p).read_text(encoding="utf-8") for p in PAGES}
    next_css = read_linked_css(pages[NEXT_PAGE], dist)
    problems = check(legacy_path.read_text(encoding="utf-8"), pages, next_css, dist)
    if problems:
        print(f"FAIL: {len(problems)} problem(s) in {dist}", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    print(f"OK: legacy parity and analytics hold for {', '.join(PAGES)}, and {NEXT_PAGE} styles are self-hosted with .sr-only, and #glance/<h1>, the skip link/landmarks, the motion head script and the link-preview tags and images hold, in {dist}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
