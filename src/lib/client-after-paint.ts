/**
 * `client:afterpaint`, a custom Astro client directive (registered in astro.config.mjs) for the /next
 * React islands (Story 2.5): hydrate eagerly, but only after the page has loaded and painted.
 *
 * Why not `client:load`: React is the first island renderer on /next (~65 KB gzip). With `client:load` its
 * download and evaluation start before the Glance portrait (the LCP element) is painted, and the mobile Lighthouse
 * LCP rose from 1.81 s to 2.2–2.5 s, over the 2.0 s gate. `client:idle` did not help (requestIdleCallback
 * fires almost at once). Waiting for `load` + two animation frames (after the first paint) + an idle slot
 * keeps the islands off the LCP's critical path; the HUD is hidden while the Glance Card is in view anyway.
 */
import type { ClientDirective } from 'astro';

/** How long to wait for an idle slot before hydrating anyway. */
export const IDLE_TIMEOUT_MS = 1000;

/** If `load` hasn't fired by then (a slow image or font), hydrate anyway. */
export const FALLBACK_MS = 3000;

/** Runs `run` at most once: after load + two frames + idle, or after FALLBACK_MS, whichever comes first. */
export function afterPaint(run: () => void, win: Window = window): void {
  let done = false;
  const once = () => {
    if (done) return;
    done = true;
    win.clearTimeout(fallback);
    run();
  };
  const fallback = win.setTimeout(once, FALLBACK_MS);
  const idle = () => {
    // Older Safari has no requestIdleCallback.
    if (typeof win.requestIdleCallback === 'function') win.requestIdleCallback(once, { timeout: IDLE_TIMEOUT_MS });
    else win.setTimeout(once, 1);
  };
  const painted = () => win.requestAnimationFrame(() => win.requestAnimationFrame(idle));
  if (win.document.readyState === 'complete') painted();
  else win.addEventListener('load', painted, { once: true });
}

const afterPaintDirective: ClientDirective = (load) => {
  afterPaint(() => {
    load()
      .then((hydrate) => hydrate())
      .catch(() => {});
  });
};

export default afterPaintDirective;

declare module 'astro' {
  interface AstroClientDirectives {
    'client:afterpaint'?: boolean;
  }
}
