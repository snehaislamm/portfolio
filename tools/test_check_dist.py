"""Tests for tools/check_dist.py. Run: python -m unittest discover -s tools -p "test_*.py"."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_dist  # noqa: E402

FONT = '<link href="https://fonts.example/css?family=Mono" rel="stylesheet">'
STYLE = "<style>\r\nbody { color: red; }\r\n</style>"
BODY = (
    '<a href="#about" aria-label="About">About</a>'
    '<img src="/assets/character/me.png" alt="Me">'
    '<a href="/Sneha_Islam_Resume.pdf">CV</a>'
)
SCRIPT = "<script>\r\ndocument.body.dataset.ready = '1';\r\n</script>"
VA = (
    "<script>window.va = window.va || function () {};</script>"
    '<script defer src="/_vercel/insights/script.js"></script>'
)
ANALYTICS = (
    '<vercel-analytics data-props="{}"></vercel-analytics>'
    '<script type="module" src="/_astro/analytics.abc.js"></script>'
)

LEGACY = f"<!DOCTYPE html><html><head><title>T</title>\r\n{FONT}\r\n{STYLE}\r\n{VA}</head><body>{BODY}{SCRIPT}</body></html>"


def built(head: str = f"{FONT}{STYLE.replace(chr(13), '')}", body: str = f"{BODY}{SCRIPT}", analytics: str = ANALYTICS,
          html_attrs: str = "") -> str:
    return f'<!DOCTYPE html><html{html_attrs}><head><meta charset="UTF-8"><title>T</title>{head}</head><body>{body}{analytics}</body></html>'


MOTION_SCRIPT = (
    "<script>var s=localStorage.getItem('fabline:motion');"
    "document.documentElement.setAttribute('data-motion',s==='on'?'on':'off');</script>"
)
MOTION_ATTRS = ' lang="en" data-motion="off"'


def next_built(head: str = "", body: str = "", analytics: str = ANALYTICS, motion: str = MOTION_SCRIPT,
               html_attrs: str = MOTION_ATTRS) -> str:
    """A /next page: the motion head script first in <head>, then `head`."""
    return built(head=f"{motion}{head}", body=body, analytics=analytics, html_attrs=html_attrs)


SKIP = '<a class="skip-link" href="#main">Skip to content</a>'
GLANCE = '<section id="glance" data-next="character"><h1>N</h1><a href="#character">Start</a></section>'
HUD = (
    '<astro-island client="afterpaint" component-url="/_astro/Hud.x.js"><header class="hud hud--hidden" inert="">'
    '<a href="/r.pdf">R</a><button>More</button></header></astro-island>'
    '<astro-island client="afterpaint" component-url="/_astro/TrackController.x.js"></astro-island>'
)
NEXT_BODY = f'{SKIP}{GLANCE}{HUD}<main id="main"><section id="character"></section><div id="track"></div></main>'
NEXT = next_built(body=NEXT_BODY)


class CheckDistTest(unittest.TestCase):
    def problems(self, index: str, nxt: str = NEXT) -> list[str]:
        return check_dist.check(LEGACY, {"index.html": index, "next/index.html": nxt})

    def assertFails(self, problems: list[str], needle: str) -> None:
        self.assertTrue(problems, "expected at least one problem")
        self.assertTrue(any(needle in p for p in problems), f"{needle!r} not in {problems}")

    def test_good_pair_passes(self) -> None:
        self.assertEqual(self.problems(built()), [])

    def test_dropped_style_fails(self) -> None:
        self.assertFails(self.problems(built(head=FONT)), "missing legacy <style>")

    def test_changed_style_fails(self) -> None:
        self.assertFails(self.problems(built(head=f"{FONT}<style>body{{}}</style>")), "missing legacy <style>")

    def test_dropped_font_link_fails(self) -> None:
        self.assertFails(self.problems(built(head=STYLE)), "missing legacy <link>")

    def test_dropped_script_fails(self) -> None:
        self.assertFails(self.problems(built(body=BODY)), "inline <body> <script>s differ")

    def test_altered_href_fails(self) -> None:
        problems = self.problems(built(body=BODY.replace("#about", "#abuot") + SCRIPT))
        self.assertFails(problems, "lost href='#about'")
        self.assertFails(problems, "gained href='#abuot'")

    def test_no_analytics_loader_fails(self) -> None:
        problems = self.problems(built(analytics='<vercel-analytics></vercel-analytics>'))
        self.assertFails(problems, "index.html: expected exactly one /_astro module <script>, found 0")

    def test_two_analytics_loaders_fails(self) -> None:
        problems = self.problems(built(), next_built(body="", analytics=ANALYTICS * 2))
        self.assertFails(problems, "next/index.html: expected exactly one <vercel-analytics>, found 2")
        self.assertFails(problems, "next/index.html: expected exactly one /_astro module <script>, found 2")

    def test_no_analytics_tag_fails(self) -> None:
        problems = self.problems(built(analytics='<script type="module" src="/_astro/analytics.abc.js"></script>'))
        self.assertFails(problems, "index.html: expected exactly one <vercel-analytics>, found 0")

    def test_extra_island_module_script_passes(self) -> None:
        island = '<script type="module" src="/_astro/client.xyz.js"></script>'
        self.assertEqual(self.problems(built(), next_built(body=NEXT_BODY + island)), [])
        # On / an island is not an analytics problem, but it is a parity change to the legacy body.
        self.assertEqual(
            self.problems(built(body=f"{island}{BODY}{SCRIPT}")),
            ["index.html: <body> gained src='/_astro/client.xyz.js' (x1)"],
        )

    def test_gained_head_style_fails(self) -> None:
        self.assertFails(self.problems(built(head=f"{FONT}{STYLE}<style>main{{}}</style>")), "gained <style>")

    def test_duplicated_head_style_fails(self) -> None:
        self.assertFails(self.problems(built(head=f"{FONT}{STYLE}{STYLE}")), "gained <style>")

    def test_gained_head_link_fails(self) -> None:
        extra = '<link rel="stylesheet" href="/_astro/global.css">'
        self.assertFails(self.problems(built(head=f"{FONT}{extra}{STYLE}")), "gained <link> '/_astro/global.css'")

    def test_window_va_leftover_fails(self) -> None:
        problems = self.problems(built(head=f"{FONT}{STYLE}<script>window.va('x')</script>"))
        self.assertFails(problems, "index.html: hand-written analytics leftover 'window.va'")

    def test_insights_leftover_fails(self) -> None:
        problems = self.problems(built(), built(head='<script defer src="/_vercel/insights/script.js"></script>'))
        self.assertFails(problems, "next/index.html: hand-written analytics leftover '_vercel/insights'")

    # --- rule 3: /next styles ---------------------------------------------------
    NEXT_LINK = '<link rel="stylesheet" href="/_astro/next.abc.css">'
    GOOD_CSS = ":root{--color-coal:#1a1a17}.sr-only{position:absolute}@font-face{src:url(/_astro/mono.x1.woff2) format('woff2')}"

    def next_problems(self, head: str = NEXT_LINK, css: dict[str, str | None] | None = None) -> list[str]:
        nxt = next_built(head=head, body=NEXT_BODY)
        return check_dist.check(LEGACY, {"index.html": built(), "next/index.html": nxt},
                                {"/_astro/next.abc.css": self.GOOD_CSS} if css is None else css)

    def test_next_styles_pass(self) -> None:
        self.assertEqual(self.next_problems(), [])

    def test_next_google_fonts_link_fails(self) -> None:
        gf = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=X">'
        self.assertFails(self.next_problems(head=self.NEXT_LINK + gf), "next/index.html: references fonts.googleapis.com")

    def test_next_gstatic_in_css_fails(self) -> None:
        css = {"/_astro/next.abc.css": self.GOOD_CSS + "@font-face{src:url(https://fonts.gstatic.com/x.woff2)}"}
        self.assertFails(self.next_problems(css=css), "/_astro/next.abc.css references fonts.gstatic.com")

    def test_next_no_stylesheet_fails(self) -> None:
        self.assertFails(self.next_problems(head="", css={}), "links no /_astro/*.css stylesheet")

    def test_next_missing_css_file_fails(self) -> None:
        self.assertFails(self.next_problems(css={"/_astro/next.abc.css": None}), "not found in dist")

    def test_next_no_woff2_fails(self) -> None:
        css = {"/_astro/next.abc.css": ":root{--color-coal:#1a1a17}"}
        self.assertFails(self.next_problems(css=css), "no self-hosted /_astro/*.woff2 font")

    def test_next_no_tokens_fails(self) -> None:
        css = {"/_astro/next.abc.css": "@font-face{src:url(/_astro/mono.x1.woff2)}"}
        self.assertFails(self.next_problems(css=css), "does not define --color-coal")

    def test_next_no_sr_only_fails(self) -> None:
        css = {"/_astro/next.abc.css": self.GOOD_CSS.replace(".sr-only", ".sr-only-ish")}
        self.assertFails(self.next_problems(css=css), "CSS defines no .sr-only rule")

    # --- rule 4: /next page structure -------------------------------------------
    def test_next_page_structure_passes(self) -> None:
        self.assertEqual(check_dist.check_next_page(NEXT), [])

    def test_next_glance_target_missing_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace('id="character"', 'id="charactr"'))
        self.assertFails(self.problems(built(), nxt), "#glance data-next='character' names no element id")

    def test_next_glance_target_not_character_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace('data-next="character"', 'data-next="track"'))
        self.assertFails(self.problems(built(), nxt), "#glance data-next='track', expected 'character'")

    def test_next_character_not_a_section_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace('<section id="character"></section>', '<div id="character"></div>'))
        self.assertFails(self.problems(built(), nxt), 'no <section id="character">')

    def test_next_character_before_glance_fails(self) -> None:
        body = (
            '<main><section id="character"></section><section id="glance" data-next="character"><h1>N</h1></section>'
            '<div id="track"></div></main>'
        )
        self.assertFails(self.problems(built(), next_built(body=body)), "#character must come after #glance and before #track")

    def test_next_character_after_track_fails(self) -> None:
        body = (
            '<main><section id="glance" data-next="character"><h1>N</h1></section><div id="track"></div>'
            '<section id="character"></section></main>'
        )
        self.assertFails(self.problems(built(), next_built(body=body)), "#character must come after #glance and before #track")

    def test_next_no_track_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace('<div id="track"></div>', ""))
        self.assertFails(self.problems(built(), nxt), "#character must come after #glance and before #track")

    def test_next_no_glance_fails(self) -> None:
        nxt = next_built(body="<main><h1>N</h1></main>")
        self.assertFails(self.problems(built(), nxt), "no #glance with a data-next target")

    def test_next_two_h1_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY + "<h1>again</h1>")
        self.assertFails(self.problems(built(), nxt), "expected exactly one <h1>, found 2")

    def test_next_no_h1_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace("<h1>N</h1>", ""))
        self.assertFails(self.problems(built(), nxt), "expected exactly one <h1>, found 0")

    # --- rule 4: landmarks and focus order (Story 2.5) -----------------------------
    def test_next_landmarks_pass(self) -> None:
        self.assertEqual(check_dist.check_landmarks(check_dist.parse(NEXT), "next/index.html"), [])

    def test_next_no_skip_link_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace(SKIP, ""))
        self.assertFails(self.problems(built(), nxt), 'the first focusable element must be <a class="skip-link" href="#main">, found <a href=\'#character\'>')

    def test_next_skip_link_not_first_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace(SKIP, f"<button>x</button>{SKIP}"))
        self.assertFails(self.problems(built(), nxt), "the first focusable element must be")

    def test_next_skip_link_wrong_target_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace('href="#main"', 'href="#track"'))
        self.assertFails(self.problems(built(), nxt), "the first focusable element must be")

    def test_next_unfocusable_before_skip_link_passes(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace(SKIP, f'<div tabindex="-1"></div><a name="x"></a>{SKIP}'))
        self.assertEqual(check_dist.check_next_page(nxt), [])

    def test_next_tabindex_before_skip_link_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace(SKIP, f'<div tabindex="0"></div>{SKIP}'))
        self.assertFails(self.problems(built(), nxt), "the first focusable element must be")

    def test_next_main_without_id_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace('<main id="main">', "<main>"))
        self.assertFails(self.problems(built(), nxt), 'expected exactly one <main id="main">')

    def test_next_two_mains_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY + "<main></main>")
        self.assertFails(self.problems(built(), nxt), 'expected exactly one <main id="main">, found 2')

    def test_next_glance_inside_main_fails(self) -> None:
        body = f'{SKIP}<main id="main">{GLANCE}{HUD}<section id="character"></section><div id="track"></div></main>'
        self.assertFails(self.problems(built(), next_built(body=body)), "#glance must come before <main>")

    def test_next_character_outside_main_fails(self) -> None:
        body = f'{SKIP}{GLANCE}<section id="character"></section>{HUD}<main id="main"><div id="track"></div></main>'
        self.assertFails(self.problems(built(), next_built(body=body)), "#character must be inside <main>")

    def test_next_no_hud_header_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace(HUD, ""))
        self.assertFails(self.problems(built(), nxt), "no HUD <header> between #glance and <main>")

    def test_next_hud_island_client_load_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace('client="afterpaint" component-url="/_astro/Hud', 'client="load" component-url="/_astro/Hud'))
        self.assertFails(self.problems(built(), nxt), "the HUD island must be client=\"afterpaint\", found 'load'")

    def test_next_track_controller_client_load_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace('client="afterpaint" component-url="/_astro/Track', 'client="load" component-url="/_astro/Track'))
        self.assertFails(self.problems(built(), nxt), "the TrackController island must be client=\"afterpaint\", found 'load'")

    def test_next_no_track_controller_island_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace(
            '<astro-island client="afterpaint" component-url="/_astro/TrackController.x.js"></astro-island>', ""))
        self.assertFails(self.problems(built(), nxt), "no TrackController <astro-island>")

    def test_next_header_not_in_island_fails(self) -> None:
        hud = '<header class="hud" inert=""></header><astro-island client="afterpaint" component-url="/_astro/TrackController.x.js"></astro-island>'
        nxt = next_built(body=NEXT_BODY.replace(HUD, hud))
        self.assertFails(self.problems(built(), nxt), "the HUD <header> is not inside an <astro-island>")

    def test_next_header_after_closed_island_fails(self) -> None:
        hud = (
            '<astro-island client="afterpaint" component-url="/_astro/TrackController.x.js"></astro-island>'
            '<header class="hud" inert=""></header>'
        )
        nxt = next_built(body=NEXT_BODY.replace(HUD, hud))
        self.assertFails(self.problems(built(), nxt), "the HUD <header> is not inside an <astro-island>")

    def test_next_hud_not_inert_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY.replace(' inert=""', ""))
        self.assertFails(self.problems(built(), nxt), "must be server-rendered inert")

    # --- rule 5: motion preference ------------------------------------------------
    def test_next_motion_passes(self) -> None:
        self.assertEqual(check_dist.check_motion(NEXT, "next/index.html", expected=True), [])

    def test_next_motion_before_stylesheet_passes(self) -> None:
        self.assertEqual(self.next_problems(), [])

    def test_next_no_motion_attr_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY, html_attrs=' lang="en"')
        self.assertFails(self.problems(built(), nxt), 'expected <html data-motion="off">')

    def test_next_motion_attr_on_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY, html_attrs=' data-motion="on"')
        self.assertFails(self.problems(built(), nxt), "found 'on'")

    def test_next_no_motion_script_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY, motion="")
        self.assertFails(self.problems(built(), nxt), "no inline <head> motion script")

    def test_next_motion_script_in_body_fails(self) -> None:
        nxt = next_built(body=MOTION_SCRIPT + NEXT_BODY, motion="")
        self.assertFails(self.problems(built(), nxt), "no inline <head> motion script")

    def test_next_external_motion_script_fails(self) -> None:
        ext = '<script src="/_astro/motion.js">/* fabline:motion data-motion */</script>'
        nxt = next_built(body=NEXT_BODY, motion=ext)
        self.assertFails(self.problems(built(), nxt), "no inline <head> motion script")

    def test_next_module_motion_script_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY, motion=MOTION_SCRIPT.replace("<script>", '<script type="module">'))
        self.assertFails(self.problems(built(), nxt), "no inline <head> motion script")

    def test_next_json_motion_script_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY, motion=MOTION_SCRIPT.replace("<script>", '<script type="application/json">'))
        self.assertFails(self.problems(built(), nxt), "no inline <head> motion script")

    def test_next_text_javascript_motion_script_passes(self) -> None:
        motion = MOTION_SCRIPT.replace("<script>", '<script type="text/javascript">')
        nxt = next_built(body=NEXT_BODY, motion=motion)
        self.assertEqual(check_dist.check_motion(nxt, "next/index.html", expected=True), [])

    def test_next_two_motion_scripts_fails(self) -> None:
        nxt = next_built(body=NEXT_BODY, motion=MOTION_SCRIPT * 2)
        self.assertFails(self.problems(built(), nxt), "expected exactly one motion head script, found 2")

    def test_next_motion_script_after_stylesheet_fails(self) -> None:
        nxt = next_built(head=self.NEXT_LINK + MOTION_SCRIPT, body=NEXT_BODY, motion="")
        self.assertFails(self.problems(built(), nxt), "must come before every stylesheet")

    def test_next_motion_script_after_style_fails(self) -> None:
        nxt = next_built(head="<style>a{}</style>" + MOTION_SCRIPT, body=NEXT_BODY, motion="")
        self.assertFails(self.problems(built(), nxt), "must come before every stylesheet")

    def test_index_motion_attr_fails(self) -> None:
        index = built(html_attrs=' data-motion="off"')
        self.assertFails(self.problems(index), "index.html: <html> must not carry data-motion")

    def test_index_motion_script_fails(self) -> None:
        index = built(head=f"{MOTION_SCRIPT}{FONT}{STYLE.replace(chr(13), '')}")
        self.assertFails(self.problems(index), "index.html: must not include the motion head script")

    def test_main_reports_missing_dist(self) -> None:
        legacy = Path(__file__).resolve().parents[1] / "legacy" / "index.html"
        self.assertTrue(legacy.is_file())
        self.assertEqual(check_dist.main(["check_dist.py", str(legacy), "no-such-dist"]), 2)


SITE = "https://snehaislam.vercel.app"
SEO_DESC = "A short description."
SEO_HEAD = (
    "<title>Sneha Islam &mdash; Nano</title>"
    '<meta name="robots" content="noindex">'
    f'<meta name="description" content="{SEO_DESC}">'
    f'<link rel="canonical" href="{SITE}/">'
    '<meta property="og:type" content="website">'
    '<meta property="og:site_name" content="Sneha Islam">'
    '<meta property="og:title" content="Sneha Islam — Nano">'
    f'<meta property="og:description" content="{SEO_DESC}">'
    f'<meta property="og:url" content="{SITE}/">'
    f'<meta property="og:image" content="{SITE}/og/sneha-og.jpg">'
    '<meta property="og:image:width" content="1200">'
    '<meta property="og:image:height" content="630">'
    '<meta property="og:image:alt" content="Illustration">'
    '<meta name="twitter:card" content="summary_large_image">'
    '<meta name="twitter:title" content="Sneha Islam — Nano">'
    f'<meta name="twitter:description" content="{SEO_DESC}">'
    f'<meta name="twitter:image" content="{SITE}/og/sneha-og.jpg">'
    '<meta name="twitter:image:alt" content="Illustration">'
    '<link rel="icon" href="/favicon.png" sizes="32x32" type="image/png">'
    '<link rel="apple-touch-icon" href="/apple-touch-icon.png">'
)


def seo_page(head: str = SEO_HEAD) -> str:
    return f'<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">{head}</head><body></body></html>'


def jpeg(width: int, height: int, pad: int = 0) -> bytes:
    """A minimal JPEG header: SOI, an APP0 segment (padded by `pad` bytes), a progressive SOF2 frame, EOI."""

    def seg(marker: int, body: bytes) -> bytes:
        return b"\xff" + bytes([marker]) + (len(body) + 2).to_bytes(2, "big") + body

    sof = b"\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x03" + b"\x01\x22\x00" * 3
    out = b"\xff\xd8" + seg(0xE0, b"JFIF\x00" + b"\x00" * 9)
    while pad > 0:  # a segment holds at most 65533 bytes
        chunk = min(pad, 65000)
        out += seg(0xE1, b"\x00" * chunk)
        pad -= chunk
    return out + seg(0xC2, sof) + b"\xff\xd9"


def png(width: int, height: int) -> bytes:
    """A minimal PNG header: signature and IHDR chunk."""
    ihdr = width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00"
    return b"\x89PNG\r\n\x1a\n" + len(ihdr).to_bytes(4, "big") + b"IHDR" + ihdr + b"\x00" * 4


class CheckSeoTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dist = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dist, ignore_errors=True)
        (self.dist / "og").mkdir()
        (self.dist / "og" / "sneha-og.jpg").write_bytes(jpeg(1200, 630))
        (self.dist / "favicon.png").write_bytes(png(32, 32))
        (self.dist / "apple-touch-icon.png").write_bytes(png(180, 180))
        (self.dist / "favicon.ico").write_bytes(b"\x00\x00\x01\x00\x02\x00")

    def seo(self, head: str = SEO_HEAD) -> list[str]:
        return check_dist.check_seo(seo_page(head), self.dist)

    def assertFails(self, problems: list[str], needle: str) -> None:
        self.assertTrue(any(needle in p for p in problems), f"{needle!r} not in {problems}")

    def test_good_page_passes(self) -> None:
        self.assertEqual(self.seo(), [])

    def test_jpeg_size_reads_sof(self) -> None:
        self.assertEqual(check_dist.jpeg_size(jpeg(1200, 630)), (1200, 630))
        self.assertEqual(check_dist.jpeg_size(jpeg(800, 600, pad=300)), (800, 600))
        self.assertIsNone(check_dist.jpeg_size(b"\x89PNG\r\n\x1a\n"))
        self.assertIsNone(check_dist.jpeg_size(b"\xff\xd8\xff\xd9"))

    def test_missing_tag_fails_naming_it(self) -> None:
        cases = {
            '<meta name="twitter:card" content="summary_large_image">': '"twitter:card", found 0',
            '<meta property="og:image:alt" content="Illustration">': '"og:image:alt", found 0',
            '<meta property="og:site_name" content="Sneha Islam">': '"og:site_name", found 0',
            '<meta property="og:type" content="website">': '"og:type", found 0',
            f'<meta name="description" content="{SEO_DESC}">': '"description", found 0',
            f'<link rel="canonical" href="{SITE}/">': 'rel="canonical">, found 0',
            '<link rel="apple-touch-icon" href="/apple-touch-icon.png">': 'rel="apple-touch-icon"',
            '<link rel="icon" href="/favicon.png" sizes="32x32" type="image/png">': 'href="/favicon.png"',
            "<title>Sneha Islam &mdash; Nano</title>": "no non-empty <title>",
        }
        for tag, needle in cases.items():
            with self.subTest(tag=tag):
                self.assertFails(self.seo(SEO_HEAD.replace(tag, "")), needle)

    def test_long_description_fails(self) -> None:
        self.assertFails(self.seo(SEO_HEAD.replace(f'content="{SEO_DESC}"', f'content="{"x" * 156}"')), "156 characters")

    def test_relative_url_fails(self) -> None:
        head = SEO_HEAD.replace(f'content="{SITE}/og/sneha-og.jpg"', 'content="/og/sneha-og.jpg"', 1)
        self.assertFails(self.seo(head), "\"og:image\" '/og/sneha-og.jpg' is not an absolute")
        head = SEO_HEAD.replace(f'<link rel="canonical" href="{SITE}/">', '<link rel="canonical" href="/">')
        self.assertFails(self.seo(head), "canonical href '/'")

    def test_other_host_fails(self) -> None:
        head = SEO_HEAD.replace(f'<meta property="og:url" content="{SITE}/">',
                                f'<meta property="og:url" content="{SITE}.example.com/">')
        self.assertFails(self.seo(head), '"og:url"')

    def test_wrong_declared_dimensions_fail(self) -> None:
        self.assertFails(self.seo(SEO_HEAD.replace('content="630"', 'content="600"')), "\"og:image:height\" is '600'")

    def test_noindex_removed_fails(self) -> None:
        self.assertFails(self.seo(SEO_HEAD.replace('<meta name="robots" content="noindex">', "")), "noindex")

    def test_mismatched_og_title_fails(self) -> None:
        head = SEO_HEAD.replace('<meta property="og:title" content="Sneha Islam — Nano">',
                                '<meta property="og:title" content="The Fab Line">')
        self.assertFails(self.seo(head), '"og:title" differs')

    def test_wrong_jpeg_size_fails(self) -> None:
        (self.dist / "og" / "sneha-og.jpg").write_bytes(jpeg(1200, 600))
        self.assertFails(self.seo(), "is 1200x600, expected 1200x630")

    def test_not_a_jpeg_fails(self) -> None:
        (self.dist / "og" / "sneha-og.jpg").write_bytes(b"\x89PNG\r\n\x1a\n")
        self.assertFails(self.seo(), "is not a JPEG")

    def test_too_big_jpeg_fails(self) -> None:
        (self.dist / "og" / "sneha-og.jpg").write_bytes(jpeg(1200, 630, pad=150 * 1024))
        self.assertFails(self.seo(), "KB (max 150 KB)")

    def test_missing_og_file_fails(self) -> None:
        (self.dist / "og" / "sneha-og.jpg").unlink()
        self.assertFails(self.seo(), "not found in dist")

    def test_missing_favicon_fails(self) -> None:
        (self.dist / "favicon.ico").unlink()
        self.assertFails(self.seo(), "favicon.ico not found")

    def test_wrong_size_favicon_png_fails(self) -> None:
        (self.dist / "favicon.png").write_bytes(png(16, 16))
        self.assertFails(self.seo(), "favicon.png is 16x16, expected 32x32")

    def test_non_png_apple_touch_icon_fails(self) -> None:
        (self.dist / "apple-touch-icon.png").write_bytes(b"\xff\xd8\xff\xe0 not a png at all....")
        self.assertFails(self.seo(), "apple-touch-icon.png is not a PNG")

    def test_non_ico_favicon_fails(self) -> None:
        (self.dist / "favicon.ico").write_bytes(png(32, 32))
        self.assertFails(self.seo(), "favicon.ico is not an ICO file")

    def test_png_size_reads_ihdr(self) -> None:
        self.assertEqual(check_dist.png_size(png(180, 180)), (180, 180))
        self.assertIsNone(check_dist.png_size(b"x"))

    def test_legacy_page_with_preview_tags_fails(self) -> None:
        self.assertEqual(check_dist.check_no_seo(built()), [])
        self.assertFails(check_dist.check_no_seo(seo_page()), "legacy page gained link-preview tags")

    def test_check_runs_seo_only_with_dist(self) -> None:
        pages = {"index.html": built(), "next/index.html": NEXT}
        self.assertEqual(check_dist.check(LEGACY, pages), [])
        self.assertFails(check_dist.check(LEGACY, pages, dist=self.dist), '"description", found 0')
        seo_next = NEXT.replace("<title>T</title>", SEO_HEAD)
        self.assertEqual(check_dist.check(LEGACY, {"index.html": built(), "next/index.html": seo_next}, dist=self.dist), [])


if __name__ == "__main__":
    unittest.main()
