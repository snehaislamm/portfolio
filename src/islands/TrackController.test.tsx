// @vitest-environment happy-dom
/**
 * TrackController (Story 2.5): the only viewport observer. One IntersectionObserver on #glance at 0.5,
 * written through setGlanceInView; disconnected on unmount; no #glance or no IO -> false (HUD shown).
 */
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { renderToString } from 'react-dom/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { $glanceInView, setGlanceInView } from '../game/state';
import ErrorBoundary from './ErrorBoundary';
import TrackController from './TrackController';

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

type Callback = (entries: Array<Partial<IntersectionObserverEntry>>) => void;

class FakeIO {
  static instances: FakeIO[] = [];
  observed: Element[] = [];
  disconnected = false;
  constructor(
    public callback: Callback,
    public options: IntersectionObserverInit,
  ) {
    FakeIO.instances.push(this);
  }
  observe(el: Element) {
    this.observed.push(el);
  }
  unobserve() {}
  disconnect() {
    this.disconnected = true;
  }
  takeRecords() {
    return [];
  }
}

let host: HTMLDivElement;
let root: Root;

function mount() {
  host = document.createElement('div');
  document.body.append(host);
  root = createRoot(host);
  act(() => root.render(<TrackController />));
}

beforeEach(() => {
  FakeIO.instances = [];
  setGlanceInView(true);
});

afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
  document.getElementById('glance')?.remove();
  vi.unstubAllGlobals();
});

function addGlance() {
  const glance = document.createElement('section');
  glance.id = 'glance';
  document.body.prepend(glance);
  return glance;
}

describe('TrackController', () => {
  it('renders nothing (server and client)', () => {
    expect(renderToString(<TrackController />)).toBe('');
    vi.stubGlobal('IntersectionObserver', FakeIO);
    addGlance();
    mount();
    expect(host.innerHTML).toBe('');
  });

  it('observes #glance with one IntersectionObserver (thresholds around 0.5)', () => {
    vi.stubGlobal('IntersectionObserver', FakeIO);
    const glance = addGlance();
    mount();
    expect(FakeIO.instances).toHaveLength(1);
    expect(FakeIO.instances[0].options.threshold).toEqual([0, 0.25, 0.5, 0.75, 1]);
    expect(FakeIO.instances[0].observed).toEqual([glance]);
  });

  it('writes glanceInView from the observer', () => {
    vi.stubGlobal('IntersectionObserver', FakeIO);
    const glance = addGlance();
    mount();
    const io = FakeIO.instances[0];
    act(() => io.callback([{ target: glance, isIntersecting: true, intersectionRatio: 0.3 }]));
    expect($glanceInView.get()).toBe(false);
    act(() => io.callback([{ target: glance, isIntersecting: true, intersectionRatio: 0.6 }]));
    expect($glanceInView.get()).toBe(true);
    act(() => io.callback([{ target: glance, isIntersecting: false, intersectionRatio: 0 }]));
    expect($glanceInView.get()).toBe(false);
  });

  it('a card taller than 2x the viewport counts as in view while it fills half the viewport', () => {
    vi.stubGlobal('IntersectionObserver', FakeIO);
    const glance = addGlance();
    mount();
    const io = FakeIO.instances[0];
    const rootBounds = { height: 400 } as DOMRectReadOnly;
    // Card 1000 px tall in a 400 px viewport: ratio can never reach 0.5.
    act(() =>
      io.callback([
        { target: glance, isIntersecting: true, intersectionRatio: 0.4, rootBounds, intersectionRect: { height: 400 } as DOMRectReadOnly },
      ]),
    );
    expect($glanceInView.get()).toBe(true);
    act(() =>
      io.callback([
        { target: glance, isIntersecting: true, intersectionRatio: 0.1, rootBounds, intersectionRect: { height: 100 } as DOMRectReadOnly },
      ]),
    );
    expect($glanceInView.get()).toBe(false);
  });

  it('a crash inside the controller shows the HUD (boundary sets glanceInView false)', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    vi.spyOn(document, 'getElementById').mockImplementation(() => {
      throw new Error('boom');
    });
    mount();
    expect(host.innerHTML).toBe('');
    expect($glanceInView.get()).toBe(false);
    vi.restoreAllMocks();
  });

  it('disconnects on unmount', () => {
    vi.stubGlobal('IntersectionObserver', FakeIO);
    addGlance();
    mount();
    act(() => root.unmount());
    expect(FakeIO.instances[0].disconnected).toBe(true);
  });

  it('no #glance -> glanceInView false', () => {
    vi.stubGlobal('IntersectionObserver', FakeIO);
    mount();
    expect(FakeIO.instances).toHaveLength(0);
    expect($glanceInView.get()).toBe(false);
  });

  it('no IntersectionObserver -> glanceInView false', () => {
    vi.stubGlobal('IntersectionObserver', undefined);
    addGlance();
    mount();
    expect($glanceInView.get()).toBe(false);
  });
});

describe('ErrorBoundary', () => {
  it('calls onError when a child throws', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    const onError = vi.fn();
    function Boom(): never {
      throw new Error('boom');
    }
    host = document.createElement('div');
    document.body.append(host);
    root = createRoot(host);
    act(() =>
      root.render(
        <ErrorBoundary onError={onError}>
          <Boom />
        </ErrorBoundary>,
      ),
    );
    expect(host.innerHTML).toBe('');
    expect(onError).toHaveBeenCalledOnce();
    vi.restoreAllMocks();
  });

  it('renders children, and null when a child throws', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    function Boom(): never {
      throw new Error('boom');
    }
    host = document.createElement('div');
    document.body.append(host);
    root = createRoot(host);
    act(() =>
      root.render(
        <ErrorBoundary>
          <p>ok</p>
        </ErrorBoundary>,
      ),
    );
    expect(host.innerHTML).toBe('<p>ok</p>');
    act(() =>
      root.render(
        <ErrorBoundary>
          <Boom />
        </ErrorBoundary>,
      ),
    );
    expect(host.innerHTML).toBe('');
    vi.restoreAllMocks();
  });
});
