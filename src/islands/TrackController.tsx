/**
 * TrackController (Story 2.5, extended in Story 3.5): the only viewport observer on /next (AD-5).
 * Epic 2's minimal version tracks one thing: whether the Glance Card (#glance) is in view, written to the
 * store through `setGlanceInView`. "In view" = at least half the card is visible, or the visible part fills
 * at least half the viewport (a card taller than 2x the viewport: 400% zoom, landscape phones).
 * One IntersectionObserver, disconnected on unmount. With no #glance or no IntersectionObserver it reports
 * `false`, so the HUD is shown; if the controller itself throws, its error boundary does the same.
 * Renders nothing.
 */
import { useEffect } from 'react';
import { setGlanceInView } from '../game/state';
import ErrorBoundary from './ErrorBoundary';

export const GLANCE_THRESHOLD = 0.5;
export const THRESHOLDS = [0, 0.25, 0.5, 0.75, 1];

/** Whether an observer entry counts as "Glance Card in view". */
export function glanceVisible(entry: IntersectionObserverEntry): boolean {
  if (!entry.isIntersecting) return false;
  if (entry.intersectionRatio >= GLANCE_THRESHOLD) return true;
  const viewport = entry.rootBounds?.height ?? Infinity;
  return (entry.intersectionRect?.height ?? 0) >= GLANCE_THRESHOLD * viewport;
}

function Controller() {
  useEffect(() => {
    const glance = document.getElementById('glance');
    if (!glance || typeof IntersectionObserver === 'undefined') {
      setGlanceInView(false);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.target === glance) {
            setGlanceInView(glanceVisible(entry));
          }
        }
      },
      { threshold: THRESHOLDS },
    );
    observer.observe(glance);
    return () => observer.disconnect();
  }, []);
  return null;
}

export default function TrackController() {
  return (
    <ErrorBoundary onError={() => setGlanceInView(false)}>
      <Controller />
    </ErrorBoundary>
  );
}
