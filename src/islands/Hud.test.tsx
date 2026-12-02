// @vitest-environment happy-dom
/**
 * HUD island (Story 2.5): every row of the spec's I/O matrix that the island owns, plus the static
 * structure (control order, hrefs, target/rel, sr-only names, gold only on Résumé, no aria-label).
 * Uses the real ui.json / profile.json strings.
 */
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { renderToString } from 'react-dom/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import profileJson from '../content/profile.json';
import uiJson from '../content/ui.json';
import { $motion, $openOverlay, closeOverlay, setGlanceInView, setMotion } from '../game/state';
import Hud, { AVATAR_SRC, COPIED_MS, type HudProps } from './Hud';

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { profile } = profileJson;
const { ui } = uiJson;
const props: HudProps = {
  name: profile.name,
  contact: {
    email: profile.contact.email,
    linkedin: profile.contact.linkedin,
    github: profile.contact.github,
    resume: profile.contact.resume,
  },
  ui: {
    resume: ui.resume,
    email: ui.email,
    linkedin: ui.linkedin,
    github: ui.github,
    more: ui.more,
    motionOn: ui.motionOn,
    motionOff: ui.motionOff,
    copied: ui.copied,
    clipboardFallback: ui.clipboardFallback,
    opensInNewTab: ui.opensInNewTab,
  },
};

let host: HTMLDivElement;
let root: Root;

function mount(p: HudProps = props) {
  host = document.createElement('div');
  document.body.append(host);
  root = createRoot(host);
  act(() => root.render(<Hud {...p} />));
}

const header = () => host.querySelector('header')!;
const controls = () => [...header().querySelectorAll<HTMLElement>('.hud__controls > a, .hud__controls > div > button')];
const emailButton = () => controls()[1] as HTMLButtonElement;
const moreButton = () => controls()[4] as HTMLButtonElement;
const menu = () => host.querySelector<HTMLElement>('.hud-menu');
const liveRegion = () => header().querySelector('[role="status"]')!;
const srText = (el: Element) => [...el.querySelectorAll('.sr-only')].map((s) => s.textContent!.trim());

function setClipboard(writeText: ((text: string) => Promise<void>) | undefined) {
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: writeText ? { writeText } : undefined,
  });
}

function key(el: Element, k: string, init: KeyboardEventInit = {}) {
  act(() => {
    el.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true, ...init }));
  });
}

beforeEach(() => {
  act(() => {
    closeOverlay();
    setGlanceInView(true);
    setMotion('on');
  });
});

afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
  vi.useRealTimers();
  vi.restoreAllMocks();
  setClipboard(undefined);
});

describe('server markup (no JS)', () => {
  it('is a hidden, inert <header> with no menu or fallback content, and no image preload', () => {
    const html = renderToString(<Hud {...props} />);
    expect(html).toMatch(/^<header class="hud hud--hidden" inert="">/);
    expect(html).not.toContain('preload');
    expect(html).not.toContain('hud-menu');
    expect(html).not.toContain('<input');
    expect(html).not.toContain('aria-label');
  });
});

describe('visibility', () => {
  it('Glance in view: hidden and inert', () => {
    mount();
    expect(header().className).toContain('hud--hidden');
    expect(header().hasAttribute('inert')).toBe(true);
  });

  it('past the Glance Card: visible, not inert, every control focusable', () => {
    mount();
    act(() => setGlanceInView(false));
    expect(header().className).not.toContain('hud--hidden');
    expect(header().hasAttribute('inert')).toBe(false);
    for (const el of controls()) {
      el.focus();
      expect(document.activeElement).toBe(el);
    }
  });

  it('hiding while focus is inside moves focus to the Glance ▶ Start link', () => {
    const glance = document.createElement('section');
    glance.id = 'glance';
    glance.innerHTML = '<a href="#character">Start</a>';
    document.body.prepend(glance);
    try {
      mount();
      act(() => setGlanceInView(false));
      emailButton().focus();
      act(() => setGlanceInView(true));
      expect(document.activeElement).toBe(glance.querySelector('a'));

      // Also when the focused element was the More menu item, removed in the same render.
      act(() => setGlanceInView(false));
      act(() => moreButton().click());
      expect(document.activeElement).toBe(menu()!.querySelector('button'));
      act(() => setGlanceInView(true));
      expect(document.activeElement).toBe(glance.querySelector('a'));
    } finally {
      glance.remove();
    }
  });

  it('hiding with focus elsewhere leaves focus alone', () => {
    const outside = document.createElement('button');
    document.body.append(outside);
    try {
      mount();
      act(() => setGlanceInView(false));
      outside.focus();
      act(() => setGlanceInView(true));
      expect(document.activeElement).toBe(outside);
    } finally {
      outside.remove();
    }
  });

  it('scrolling back to the Glance Card closes the More menu', () => {
    mount();
    act(() => setGlanceInView(false));
    act(() => moreButton().click());
    expect(menu()).not.toBeNull();
    act(() => setGlanceInView(true));
    expect(menu()).toBeNull();
    expect($openOverlay.get()).toBeNull();
  });
});

describe('static structure', () => {
  it('controls in order: Résumé, Email, LinkedIn, GitHub, More', () => {
    mount();
    const [resume, email, linkedin, github, more] = controls();
    expect(controls()).toHaveLength(5);
    expect(resume.tagName).toBe('A');
    expect(resume.getAttribute('href')).toBe('/Sneha_Islam_Resume.pdf');
    expect(email.tagName).toBe('BUTTON');
    expect(email.getAttribute('title')).toBe(profile.contact.email);
    expect(linkedin.getAttribute('href')).toBe(profile.contact.linkedin);
    expect(github.getAttribute('href')).toBe(profile.contact.github);
    expect(more.tagName).toBe('BUTTON');
    expect(more.textContent).toBe(`⋯ ${ui.more}`);
    expect(more.getAttribute('aria-expanded')).toBe('false');
    expect(more.hasAttribute('aria-controls')).toBe(false);
  });

  it('Résumé, LinkedIn and GitHub open a new tab with the shared notice; names come from sr-only text', () => {
    mount();
    const [resume, , linkedin, github] = controls();
    for (const a of [resume, linkedin, github]) {
      expect(a.getAttribute('target')).toBe('_blank');
      expect(a.getAttribute('rel')).toBe('noopener');
      expect(a.querySelector('svg.newtab[aria-hidden="true"]')).not.toBeNull();
      expect(srText(a)).toContain(ui.opensInNewTab);
    }
    expect(resume.textContent).toBe(`${ui.resume} ${ui.opensInNewTab}`);
    expect(srText(linkedin)).toEqual([ui.linkedin, ui.opensInNewTab]);
    expect(srText(github)).toEqual([ui.github, ui.opensInNewTab]);
    expect(srText(emailButton())).toEqual([ui.email]);
  });

  it('no aria-label anywhere; every svg is aria-hidden and uses currentColor', () => {
    mount();
    expect(header().querySelectorAll('[aria-label]')).toHaveLength(0);
    const svgs = [...header().querySelectorAll('svg')];
    expect(svgs.length).toBeGreaterThanOrEqual(6);
    for (const svg of svgs) {
      expect(svg.getAttribute('aria-hidden')).toBe('true');
      expect(svg.getAttribute('fill')).toBe('currentColor');
    }
  });

  it('gold only on Résumé; every control is a 44 px block button', () => {
    mount();
    const gold = [...header().querySelectorAll('.hud-btn--gold')];
    expect(gold).toEqual([controls()[0]]);
    for (const el of controls()) expect(el.classList.contains('hud-btn')).toBe(true);
  });

  it('avatar: decorative, sized, with the name', () => {
    mount();
    const img = header().querySelector('img')!;
    expect(img.getAttribute('src')).toBe(AVATAR_SRC);
    expect(img.getAttribute('alt')).toBe('');
    expect(img.getAttribute('width')).toBe('36');
    expect(img.getAttribute('height')).toBe('36');
    expect(img.getAttribute('loading')).toBe('lazy');
    expect(header().querySelector('.hud__name')!.textContent).toBe(profile.name);
  });

  it('exactly one polite live region', () => {
    mount();
    const regions = header().querySelectorAll('[aria-live]');
    expect(regions).toHaveLength(1);
    expect(regions[0].getAttribute('aria-live')).toBe('polite');
  });
});

describe('Email copy', () => {
  it('copy ok: writes the address and announces "Copied" for ~2 s', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    const writeText = vi.fn(() => Promise.resolve());
    setClipboard(writeText);
    mount();
    act(() => setGlanceInView(false));
    await act(async () => emailButton().click());
    expect(writeText).toHaveBeenCalledWith(profile.contact.email);
    act(() => vi.advanceTimersByTime(0));
    expect(liveRegion().textContent).toBe(ui.copied);
    expect(host.querySelector('input')).toBeNull();
    act(() => vi.advanceTimersByTime(COPIED_MS));
    expect(liveRegion().textContent).toBe('');
  });

  it('a second copy within 2 s is announced again (cleared, then set on the next tick)', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    setClipboard(vi.fn(() => Promise.resolve()));
    mount();
    act(() => setGlanceInView(false));
    await act(async () => emailButton().click());
    act(() => vi.advanceTimersByTime(0));
    expect(liveRegion().textContent).toBe(ui.copied);
    act(() => vi.advanceTimersByTime(500));
    await act(async () => emailButton().click());
    expect(liveRegion().textContent).toBe('');
    act(() => vi.advanceTimersByTime(0));
    expect(liveRegion().textContent).toBe(ui.copied);
    act(() => vi.advanceTimersByTime(COPIED_MS - 1));
    expect(liveRegion().textContent).toBe(ui.copied);
    act(() => vi.advanceTimersByTime(1));
    expect(liveRegion().textContent).toBe('');
  });

  it.each([
    ['missing', undefined],
    ['rejects', () => Promise.reject(new Error('NotAllowedError'))],
  ])('clipboard %s: fallback with the address pre-selected and the hint; Esc closes', async (_, writeText) => {
    setClipboard(writeText);
    mount();
    act(() => setGlanceInView(false));
    await act(async () => emailButton().click());
    const input = host.querySelector('input')!;
    expect(input).not.toBeNull();
    expect(input.readOnly).toBe(true);
    expect(input.value).toBe(profile.contact.email);
    expect(document.activeElement).toBe(input);
    expect([input.selectionStart, input.selectionEnd]).toEqual([0, profile.contact.email.length]);
    expect(host.textContent).toContain(ui.clipboardFallback);
    expect(liveRegion().textContent).toBe('');
    key(input, 'Escape');
    expect(host.querySelector('input')).toBeNull();
    expect(document.activeElement).toBe(emailButton());
  });

  it('fallback closes on blur', async () => {
    setClipboard(undefined);
    mount();
    act(() => setGlanceInView(false));
    await act(async () => emailButton().click());
    act(() => host.querySelector('input')!.blur());
    expect(host.querySelector('input')).toBeNull();
  });
});

describe('More menu', () => {
  function openMenu() {
    mount();
    act(() => setGlanceInView(false));
    act(() => moreButton().click());
  }

  it('opens: aria-expanded, focus on the Motion item, $openOverlay = more', () => {
    openMenu();
    expect(moreButton().getAttribute('aria-expanded')).toBe('true');
    expect($openOverlay.get()).toBe('more');
    const m = menu()!;
    expect(m.id).toBe(moreButton().getAttribute('aria-controls'));
    const items = m.querySelectorAll('button');
    expect(items).toHaveLength(1);
    expect(document.activeElement).toBe(items[0]);
    expect(items[0].getAttribute('aria-pressed')).toBe('true');
    expect(items[0].textContent).toBe(ui.motionOn);
  });

  it('traps Tab and Shift+Tab inside the menu', () => {
    openMenu();
    const item = menu()!.querySelector('button')!;
    key(item, 'Tab');
    expect(document.activeElement).toBe(item);
    key(item, 'Tab', { shiftKey: true });
    expect(document.activeElement).toBe(item);
  });

  it('Esc closes and returns focus to More', () => {
    openMenu();
    key(menu()!.querySelector('button')!, 'Escape');
    expect(menu()).toBeNull();
    expect($openOverlay.get()).toBeNull();
    expect(moreButton().getAttribute('aria-expanded')).toBe('false');
    expect(document.activeElement).toBe(moreButton());
  });

  it('an outside click closes and returns focus to More', () => {
    openMenu();
    act(() => {
      document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }));
    });
    expect(menu()).toBeNull();
    expect(document.activeElement).toBe(moreButton());
  });

  it('clicking More again closes it', () => {
    openMenu();
    act(() => moreButton().click());
    expect(menu()).toBeNull();
    expect($openOverlay.get()).toBeNull();
  });

  it('Motion toggle: on -> setMotion("off"), <html data-motion="off">, closes, aria-pressed updates', () => {
    openMenu();
    act(() => menu()!.querySelector('button')!.click());
    expect($motion.get()).toBe('off');
    expect(document.documentElement.dataset.motion).toBe('off');
    expect(menu()).toBeNull();
    expect(document.activeElement).toBe(moreButton());

    act(() => moreButton().click());
    const item = menu()!.querySelector('button')!;
    expect(item.getAttribute('aria-pressed')).toBe('false');
    expect(item.textContent).toBe(ui.motionOff);
    act(() => item.click());
    expect($motion.get()).toBe('on');
    expect(document.documentElement.dataset.motion).toBe('on');
  });
});

describe('resilience', () => {
  it('an error inside the HUD renders nothing (error boundary)', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    mount({ ...props, contact: undefined as never });
    expect(host.innerHTML).toBe('');
  });
});

describe('store discipline (AD-5)', () => {
  it('islands never call .set() on a store atom directly', () => {
    const files = import.meta.glob(['./*.tsx', '!./*.test.tsx'], { query: '?raw', import: 'default', eager: true });
    expect(Object.keys(files).length).toBeGreaterThan(0);
    for (const [path, src] of Object.entries(files) as [string, string][]) {
      expect(src, path).not.toMatch(/\$\w+\.set\(/);
    }
  });
});
