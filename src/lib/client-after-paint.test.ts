/**
 * `client:afterpaint` (Story 2.5): hydrate only after `load`, two animation frames (first paint) and an idle
 * slot, so React stays off the Glance portrait's LCP path; or after FALLBACK_MS if `load` never comes.
 * Hydration runs at most once, and a failing chunk load is swallowed.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import afterPaintDirective, { afterPaint, FALLBACK_MS, IDLE_TIMEOUT_MS } from './client-after-paint';

interface Timer {
  cb: () => void;
  ms: number;
  cleared: boolean;
}

function fakeWindow(readyState: DocumentReadyState, idle = true) {
  const listeners: Record<string, () => void> = {};
  const frames: Array<() => void> = [];
  const idles: Array<{ cb: () => void; opts: unknown }> = [];
  const timers: Timer[] = [];
  const win: Record<string, unknown> = {
    document: { readyState },
    addEventListener: (type: string, cb: () => void) => {
      listeners[type] = cb;
    },
    requestAnimationFrame: (cb: () => void) => {
      frames.push(cb);
      return frames.length;
    },
    setTimeout: (cb: () => void, ms = 0) => {
      timers.push({ cb, ms, cleared: false });
      return timers.length;
    },
    clearTimeout: (id: number) => {
      if (timers[id - 1]) timers[id - 1].cleared = true;
    },
  };
  if (idle) {
    win.requestIdleCallback = (cb: () => void, opts: unknown) => {
      idles.push({ cb, opts });
      return idles.length;
    };
  }
  const fallback = () => timers.find((t) => t.ms === FALLBACK_MS)!;
  return { win: win as unknown as Window, listeners, frames, idles, timers, fallback };
}

/** Runs the normal path: load -> frame -> frame -> idle. */
function paint(f: ReturnType<typeof fakeWindow>) {
  f.listeners.load?.();
  f.frames[0]();
  f.frames[1]();
  f.idles[0].cb();
}

const flush = () => new Promise((r) => setTimeout(r, 0));

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('afterPaint', () => {
  it('waits for load, then two frames, then an idle slot', () => {
    const f = fakeWindow('loading');
    const run = vi.fn();
    afterPaint(run, f.win);
    expect(f.frames).toHaveLength(0);
    f.listeners.load();
    expect(f.frames).toHaveLength(1);
    f.frames[0]();
    expect(f.idles).toHaveLength(0);
    f.frames[1]();
    expect(f.idles).toHaveLength(1);
    expect(f.idles[0].opts).toEqual({ timeout: IDLE_TIMEOUT_MS });
    expect(run).not.toHaveBeenCalled();
    f.idles[0].cb();
    expect(run).toHaveBeenCalledOnce();
    expect(f.fallback().cleared).toBe(true);
  });

  it('already loaded: starts at the frames', () => {
    const f = fakeWindow('complete');
    const run = vi.fn();
    afterPaint(run, f.win);
    expect(f.listeners.load).toBeUndefined();
    paint(f);
    expect(run).toHaveBeenCalledOnce();
  });

  it('no requestIdleCallback: falls back to a short timeout', () => {
    const f = fakeWindow('complete', false);
    const run = vi.fn();
    afterPaint(run, f.win);
    f.frames[0]();
    f.frames[1]();
    const short = f.timers.find((t) => t.ms === 1)!;
    short.cb();
    expect(run).toHaveBeenCalledOnce();
  });

  it('load never fires: runs after FALLBACK_MS, and only once', () => {
    const f = fakeWindow('loading');
    const run = vi.fn();
    afterPaint(run, f.win);
    f.fallback().cb();
    expect(run).toHaveBeenCalledOnce();
    paint(f);
    expect(run).toHaveBeenCalledOnce();
  });
});

describe('client:afterpaint directive (default export)', () => {
  const directive = (load: () => Promise<() => Promise<void>>) =>
    (afterPaintDirective as unknown as (l: typeof load, o: unknown, e: unknown) => void)(load, {}, {});

  it('normal path: hydrates exactly once', async () => {
    const f = fakeWindow('loading');
    vi.stubGlobal('window', f.win);
    const hydrate = vi.fn(() => Promise.resolve());
    const load = vi.fn(() => Promise.resolve(hydrate));
    directive(load);
    expect(load).not.toHaveBeenCalled();
    paint(f);
    f.fallback().cb();
    await flush();
    expect(load).toHaveBeenCalledOnce();
    expect(hydrate).toHaveBeenCalledOnce();
  });

  it('timeout path: hydrates exactly once', async () => {
    const f = fakeWindow('loading');
    vi.stubGlobal('window', f.win);
    const hydrate = vi.fn(() => Promise.resolve());
    const load = vi.fn(() => Promise.resolve(hydrate));
    directive(load);
    f.fallback().cb();
    paint(f);
    await flush();
    expect(load).toHaveBeenCalledOnce();
    expect(hydrate).toHaveBeenCalledOnce();
  });

  it('a failing load is swallowed', async () => {
    const f = fakeWindow('complete');
    vi.stubGlobal('window', f.win);
    const load = vi.fn(() => Promise.reject(new Error('chunk failed')));
    directive(load);
    paint(f);
    await flush();
    expect(load).toHaveBeenCalledOnce();
  });
});
