---
title: 'Story 2.5 · HUD with one-click Résumé and contact'
type: 'feature'
created: '2026-11-27'
status: 'done'
baseline_commit: '9a7fa06adac821070d67378b16b0647889a3a7d6'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-4-motion-preference.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Once a recruiter scrolls past the Glance Card, the Résumé and contact links are gone. There's also no way yet to turn motion off by hand.

**Approach:** Add the first React islands:
- a HUD bar, hidden while the Glance Card is in view: avatar + name, gold Résumé, Email (copy), LinkedIn, GitHub, and "⋯ More" holding a Motion on/off toggle
- a minimal `TrackController` that only tracks `glanceInView`

Both read and write state only through `src/game/state.ts`. A skip link and the landmark order come with them.

## Boundaries & Constraints

**Always:**
- **Page order and landmarks (`next.astro`):**
  - `<a class="skip-link" href="#main">{ui.skipToContent}</a>`, first, visible on focus
  - then `<GlanceCard>`, still the page's only `<h1>`, now outside `<main>`
  - then the HUD island, rendering `<header>`
  - then `<main id="main">` holding the Character Card and `#track`
  - Tab order: skip link → Start → Résumé → HUD (Résumé → Email → LinkedIn → GitHub → More) → content
- **Store (AD-5), added to `state.ts`:**
  - `$glanceInView` (atom, initial `true`) with the sole writer `setGlanceInView(bool)`
  - `$openOverlay` (`null | 'more'`) with the sole writers `openOverlay(name)` / `closeOverlay()`
  - Islands read through `@nanostores/react` (`~2.0.1`), only after mount (spec 2.4 note).
- **Hydration (decided by Sneha 2026-11-27):** both islands use the custom `client:afterpaint` directive (`src/lib/client-after-paint.ts`: after `load`, two animation frames, then idle with a 1 s timeout), **not** `client:load`. `client:load` pushed the React first-load LCP to 2.2–2.4 s, over the 2.0 s gate; the HUD is hidden on the Glance Card anyway, so the ~1 s later hydration is only seen on direct deep links.
- **`src/islands/TrackController.tsx`** (`client:afterpaint`, renders `null`) is the only viewport observer: one `IntersectionObserver` on `#glance` at threshold 0.5 → `setGlanceInView`. It disconnects on unmount; with no `#glance` or no IO, it calls `setGlanceInView(false)`.
- **`src/islands/Hud.tsx`** (`client:afterpaint`):
  - All strings and URLs come in as props from `ui`/`profile` (AD-2).
  - **Visibility:** hidden while `$glanceInView` (`visibility:hidden` + `inert`, so no layout shift and no focus); shown otherwise.
  - **≥600 px:** a fixed top bar, `--space-hud-height`, `panel` with a 4 px `edge` bottom border. Left: avatar + name; right: the controls. `html` gets `scroll-padding-top` = HUD height.
  - **<600 px:** a fixed bottom bar with Résumé + 3 icons + More, padded by `env(safe-area-inset-bottom)`. `body` gets matching `padding-bottom`, so nothing readable is covered.
  - **Avatar:** `sneha-avatar-256.webp`, 36 px, in a black square frame, width/height set, `alt=""`, with `profile.name` (uppercase via CSS). Hidden <600 px.
  - **Résumé:** the only gold control; `<a href={profile.contact.resume} target="_blank" rel="noopener">` + the new-tab icon + sr-only `ui.opensInNewTab`.
  - **LinkedIn / GitHub:** stone icon links, new tab, the same notice. Their accessible names come from sr-only text (`ui.linkedin` / `ui.github`), not `aria-label`, so the new-tab text is still read. They use small **original** blocky icons (envelope, "in" lettermark, `</>` brackets), `aria-hidden` and `currentColor`, not brand logos.
  - **Email:** a stone icon `<button>` with `title` = the address.
    - Click → `navigator.clipboard.writeText(email)` → the polite live region (one per HUD) announces `ui.copied` for about 2 s.
    - If the clipboard is missing or rejects, show a small panel with a read-only input (pre-selected) holding the address and the text `ui.clipboardFallback`. It closes on Esc or blur.
  - **More:** a stone `<button aria-expanded aria-controls>` "⋯ {ui.more}" toggling `$openOverlay === 'more'`.
    - The menu holds one `aria-pressed` button: label `ui.motionOn` when motion is on, `ui.motionOff` when off. Clicking it calls `setMotion`.
    - On open, focus moves to the first item and Tab stays inside (trap).
    - Esc, an outside click, or choosing an item closes the menu and returns focus to More.
    - The menu content renders only while open, so there is no SSR/hydration mismatch.
  - Every control is ≥44×44 px and shows the global gold focus ring.
- **Shared new-tab pattern:** add React `src/islands/NewTabIcon.tsx` with markup identical to `NewTabNotice.astro` (same svg + sr-only span). A test compares the two rendered outputs.
- **`src/islands/ErrorBoundary.tsx`:** a class component that renders `null` on error. Both islands are wrapped in it.
- **Copy:** reuse the existing `ui` keys (`resume`, `email`, `linkedin`, `github`, `more`, `motionOn`, `motionOff`, `copied`, `clipboardFallback`, `skipToContent`, `opensInNewTab`). Add a key to `ui.json` + the strict schema only if a visible or sr-only string has no home.
- **Dev dependency:** `happy-dom` (`~21.0.4`) for island interaction tests (`// @vitest-environment happy-dom` per file).

**Never:**
- No Mini-map, XP bar, Skill Tree or Quest Log (Epic 7). No Sound toggle (Story 8.6). No HUD on the Glance Card.
- No `aria-label` that hides the new-tab text. No brand logos.
- Don't touch `legacy/` or the `/` output.
- Don't commit or push.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Glance in view | `$glanceInView` true | HUD hidden + `inert` (not focusable) | N/A |
| Past Glance | `$glanceInView` false | HUD visible, all controls focusable | N/A |
| Copy ok | clipboard resolves | Live region says "Copied" | N/A |
| Copy blocked | clipboard missing or rejects | Fallback panel, input selected, "Press Ctrl/⌘+C" | Esc/blur closes |
| More | click More | menu open, focus on Motion, `aria-expanded=true` | N/A |
| Esc / outside click | menu open | closes, focus back on More | N/A |
| Motion toggle | motion on → click | `setMotion('off')`, `<html data-motion="off">`, `aria-pressed` updates | N/A |
| Island error | Hud throws | Boundary renders null; Glance Résumé still works | N/A |
| No JS | built HTML | Skip link + Glance Résumé work; HUD SSR markup hidden | N/A |
| No IO / no `#glance` | TrackController | `setGlanceInView(false)` (HUD shown) | N/A |

</frozen-after-approval>

## Code Map

- `src/game/state.ts` (+ `state.test.ts`) -- add `$glanceInView`/`setGlanceInView` and `$openOverlay`/`openOverlay`/`closeOverlay`, sole writers, the same style as `$motion`.
- `src/pages/next.astro` -- add the skip link, move `<main id="main">` after the HUD, mount `<Hud client:afterpaint …props>` and `<TrackController client:afterpaint />`. GlanceCard stays `next="character"`.
- `src/components/ui/NewTabNotice.astro` -- the markup to mirror in `NewTabIcon.tsx`.
- `src/components/ui/Button.astro` -- the CSS reference for gold/stone bevels; the islands reuse the same classes (`btn btn--gold`/`btn--stone`) if the global styles allow, otherwise mirror them with tokens (no hex; `tokens.test.ts` scans `.tsx` too if extended).
- `src/styles/base.css` -- `.sr-only`, focus ring; add `.skip-link`.
- `src/styles/tokens.css` -- `--space-hud-height` (60 px), `--space-touch-min`.
- `src/styles/motion.test.ts` -- any HUD transition must sit under `[data-motion="on"]`.
- `tools/check_dist.py` rule 4 -- the order `#glance` → `#character` → `#track` still holds. Also assert that the first focusable element in `/next` is the skip link → `#main`, and that `<main id="main">` exists.
- `astro.config.*` -- `react()` integration is already present.

## Tasks & Acceptance

**Execution:**
- [x] `package.json` + lockfile -- `@nanostores/react ~2.0.1`; dev `happy-dom ~21.0.4`.
- [x] `src/game/state.ts` + tests -- the new atoms and writers.
- [x] `src/islands/ErrorBoundary.tsx`, `NewTabIcon.tsx`, `TrackController.tsx`, `Hud.tsx` (+ scoped CSS module or a `hud.css` imported by the island, tokens only).
- [x] `src/pages/next.astro`, `src/styles/base.css` -- skip link, landmarks, mounting.
- [x] `src/islands/*.test.tsx` (happy-dom) -- every matrix row, plus static structure (link order, hrefs, `target`/`rel`, the sr-only names, gold only on Résumé) and the NewTabIcon/NewTabNotice markup parity.
- [x] `tools/check_dist.py` + tests -- skip link first and `main#main`.

**Acceptance Criteria:**
- Given the full gate (HANDOFF §5), when run, then everything passes: total JS ≤100 KB gzip, a11y ≥0.9, `/next` LCP <2 s.
- Given `/next` at 1280 px and 390 px after scrolling past the Glance Card, when inspected, then the HUD is a top bar or a bottom bar respectively, never covers the end of the page, and Résumé opens the PDF in a new tab in 1 click.

## Implementation Notes

- **Deviation, approved by Sneha 2026-11-27: `client:afterpaint` instead of `client:load`.** React is the first island renderer on `/next` (~65 KB gzip). With `client:load`, mobile Lighthouse LCP went from 1.81 s to 2.2–2.5 s (3 runs), over the 2.0 s gate; `client:idle` gave 2.49 s (requestIdleCallback fires almost at once). The fix is a small custom directive `src/lib/client-after-paint.ts`, registered by an inline integration in `astro.config.mjs`: hydrate after `load`, two animation frames, then idle (1 s timeout). LCP is back to 1.81 s, perf 1.0, a11y 1.0, script 77 KB. The HUD is hidden while the Glance Card is in view, so hydrating slightly later is invisible in practice. To go back, replace `client:afterpaint` with `client:load` in `next.astro` (the gate will then fail on LCP).
- The HUD avatar is `loading="lazy"`: without it React 19 emits an `<link rel="preload" as="image">` for the avatar, which competes with the LCP portrait.
- `Button.astro` styles are scoped, so `src/islands/hud.css` mirrors them as `.hud-btn` / `.hud-btn--gold` / `.hud-btn--stone` (tokens only, no transitions). It also sets `html { scroll-padding-top }` from 600 px and `body { padding-bottom }` below 600 px.
- No new `ui` keys. The copy-fallback input is named by a sr-only `<label>` (`ui.email`) and described by `ui.clipboardFallback`.
- `$glanceInView` / `$openOverlay` are written only via `setGlanceInView` / `openOverlay` / `closeOverlay`; `Hud.test.tsx` scans the islands for direct `.set(` calls. The More menu (and its `$motion` read) renders only while open, after mount; the HUD stays hidden until mount, so SSR and hydration markup match.
- The menu has no `role="menu"` (it holds one `aria-pressed` toggle button, not menu items).
- `vitest.config.ts` now includes `*.test.tsx`. The NewTabIcon/NewTabNotice parity test is a node `.test.ts` (Astro container + `renderToStaticMarkup`).
- `check_dist.py` rule 4 also checks: the first focusable element is `a.skip-link[href="#main"]`; exactly one `<main id="main">`; `#glance` before `<main>`, `#character` inside it; a HUD `<header>` between them, server-rendered `inert`.
- Verified in headless Chrome after scrolling: 1280 px top bar (0–60 px), 390 px and 360 px bottom bar, the last text ends above the bar, no horizontal scroll at 360 px; More → Enter toggles `<html data-motion>` and focus goes back to More.

## Spec Change Log

## Review Triage Log

| Layer | Finding | Verdict → route | Evidence |
|---|---|---|---|
| verification-gap | Nothing checks that the islands actually hydrate: the directive's default export (`load()` → `hydrate()`) is untested, and dist has no check for `client="afterpaint"` islands or a TrackController island | medium → patch | Pre-verified: dropping `.then(h => h())`, removing `client:afterpaint`, or dropping TrackController keeps CI green while the HUD stays hidden forever. |
| edge-case-hunter | If TrackController throws (its boundary renders null) while Hud hydrates, `$glanceInView` stays `true` and the HUD never appears | medium → patch | Real: the initial value is `true`; only TrackController writes it. Fix: the boundary around TrackController calls `setGlanceInView(false)` on error. |
| blind-hunter / edge-case-hunter | The threshold-0.5 ratio never reaches 0.5 when `#glance` is taller than 2× the viewport (400% zoom, landscape phones), and float rounding near 0.5 can flicker | medium → patch | Real: `intersectionRatio` = visible / element height. Fix: in view when the card covers ≥50% of the viewport (`intersectionRect.height ≥ 0.5 × rootBounds.height`) or ratio ≥ 0.5, with a few thresholds. |
| blind-hunter / edge-case-hunter | Focus inside the HUD drops to `<body>` when the HUD becomes `inert` (scrolling back to the Glance Card) | medium → patch | Real: no focus handling on hide. Fix: if the header contains `document.activeElement` when it hides, move focus to the Glance Card's ▶ Start (`preventScroll`). |
| blind-hunter / edge-case-hunter | `client:afterpaint` waits for `load` with no cap (a slow resource delays the HUD indefinitely); `load()` has no `.catch` | low → patch | Real. A direct fix: a fallback timeout (~3 s) racing `load` + `.catch(() => {})`. |
| blind-hunter | `aria-controls` points at an id that only exists while the menu is open | low → patch | Real (invalid IDREF while closed). A direct fix: set `aria-controls` only when open. |
| blind-hunter | A second copy within 2 s isn't re-announced (same live-region text) | low → patch | Real. A direct fix: clear the region, set `copied` on the next tick. |
| blind-hunter | An outside click moves focus back to More, stealing focus | false | `pointerdown` runs before the browser's default `mousedown` focus, so the clicked control still takes focus; the frozen matrix also asks for focus back on More. |
| blind-hunter | The Motion toggle changes its label and also uses `aria-pressed` | low → reject | The frozen intent specifies both; the fix would edit the spec. |
| blind-hunter | The Email button name doesn't say "copy"; no `mailto:` | low → reject | The frozen intent/AC defines Email as copy-to-clipboard with the address in `title`. |
| blind-hunter | The Glance Card sits outside every landmark (axe `region`) | low → reject | A deliberate frozen landmark order; Lighthouse a11y is 1.0. |
| blind-hunter | `.hud-btn` duplicates `Button.astro` styles without a parity check | low → reject | Maintenance drift only; making the button styles global is a refactor beyond this story. |
| blind-hunter | The inert tests only check the attribute (happy-dom doesn't enforce `inert`) | low → reject | A tool limitation; the real browser behaviour was verified in headless Chrome. |
| blind-hunter | The store-discipline regex misses aliases and `.setKey` | low → reject | No such patterns exist; hardening the scan adds complexity. |
| blind-hunter | `hudUi` props are hand-built in the page and the test | low → reject | Cosmetic duplication. |
| blind-hunter / edge-case-hunter | `check_dist` `is_focusable` misses inert/hidden subtrees and contenteditable/media/`area` | low → reject | No such markup on `/next`. |
| blind-hunter | A misleading landmark message when `#glance` is missing | low → reject | Rule 4 already reports a missing `#glance` separately. |
| edge-case-hunter | The HUD hides while the clipboard is pending, then the fallback mounts inside the inert header | low → reject | Needs a copy then a scroll back within milliseconds. |
| edge-case-hunter | An orphan copy timeout after unmount | low → reject | The HUD never unmounts in practice; React 19 ignores the late setState. |
| edge-case-hunter | `$openOverlay='more'` set while hidden reopens the menu on show | false | Only the HUD opens `'more'`, and it is inert while hidden. |
| edge-case-hunter | `check_dist` misses `#character` placed after `</main>` | low → reject | Needs end-tag tracking in the parser; the layout is fixed in `next.astro`. |
| edge-case-hunter | `hud.css` uses literal sizes (36px, 2px, rem), not tokens | false | AD-8 governs colours; Story 2.1 already allows literal sizes with no token. |
| verification-gap | Astro passes `data-astro-cid-*` as an island prop | low → reject | Harmless; ignored by the components. |

## Verification

**Commands (PowerShell):**
- `npm run check; npm test; npm run build` -- expected: exit 0
- the full gate from `_bmad-output/HANDOFF.md` §5 -- expected: all pass

**Manual checks:**
- `npm run preview` → `/next`: the HUD appears after scrolling past the card; Tab order; More → Motion toggles `<html data-motion>`; Email copies (and the fallback with clipboard permission denied in DevTools).
