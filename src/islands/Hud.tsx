/**
 * HUD (Story 2.5): keeps Résumé and contact one click away once the Glance Card has scrolled away.
 * - Hidden (`visibility:hidden` + `inert`) while `$glanceInView`; the server markup is hidden too.
 * - ≥600 px: a fixed top bar (avatar + name, then the controls). <600 px: a fixed, safe-area-aware bottom
 *   bar (Résumé + 3 icons + More). Layout lives in ./hud.css (tokens only).
 * - Résumé (the only gold control), LinkedIn and GitHub open in a new tab with the shared NewTabIcon.
 * - Email copies the address and announces `ui.copied` in the HUD's one polite live region; if the
 *   clipboard is missing or refuses, a small panel shows the address pre-selected with `ui.clipboardFallback`.
 * - "⋯ More" toggles `$openOverlay === 'more'`: a menu with the Motion on/off toggle (`setMotion`), focus
 *   trapped inside, closed by Esc / an outside click / choosing the item (focus goes back to More).
 * Every string and URL arrives as a prop from ui.json / profile.json (AD-2); state is read and written only
 * through src/game/state.ts (AD-5). Store values are read only after mount (hydration-safe, spec 2.4 note).
 */
import { useStore } from '@nanostores/react';
import { useEffect, useId, useLayoutEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent, type RefObject } from 'react';
import { $glanceInView, $motion, $openOverlay, closeOverlay, openOverlay, setMotion } from '../game/state';
import ErrorBoundary from './ErrorBoundary';
import NewTabIcon from './NewTabIcon';
import './hud.css';

export const AVATAR_SRC = '/assets/character/sneha-avatar-256.webp';
/** How long the "Copied" announcement stays in the live region. */
export const COPIED_MS = 2000;

export interface HudProps {
  name: string;
  contact: { email: string; linkedin: string; github: string; resume: string };
  ui: {
    resume: string;
    email: string;
    linkedin: string;
    github: string;
    more: string;
    motionOn: string;
    motionOff: string;
    copied: string;
    clipboardFallback: string;
    opensInNewTab: string;
  };
}

/* Small original blocky icons (not brand logos): aria-hidden, currentColor. */
const iconProps = {
  'aria-hidden': true,
  focusable: 'false',
  shapeRendering: 'crispEdges',
  fill: 'currentColor',
  className: 'hud-icon',
} as const;

function EnvelopeIcon() {
  return (
    <svg {...iconProps} width="20" height="20" viewBox="0 0 16 16">
      <path fillRule="evenodd" d="M0 3h16v10H0zM2 5v6h12V5z" />
      <path d="M2 5h2v2H2zM4 7h2v2H4zM6 9h4v2H6zM10 7h2v2h-2zM12 5h2v2h-2z" />
    </svg>
  );
}

function LettermarkIcon() {
  return (
    <svg {...iconProps} width="20" height="20" viewBox="0 0 16 16">
      <path d="M1 2h3v3H1zM1 6h3v8H1zM6 6h6v2H6zM6 8h3v6H6zM12 7h3v7h-3z" />
    </svg>
  );
}

function BracketsIcon() {
  return (
    <svg {...iconProps} width="22" height="20" viewBox="0 0 18 16">
      <path d="M4 3h2v2H4zM2 5h2v2H2zM0 7h2v2H0zM2 9h2v2H2zM4 11h2v2H4z" />
      <path d="M9 2h2v4H9zM8 6h2v4H8zM7 10h2v4H7z" />
      <path d="M12 3h2v2h-2zM14 5h2v2h-2zM16 7h2v2h-2zM14 9h2v2h-2zM12 11h2v2h-2z" />
    </svg>
  );
}

function CopyFallback({ email, ui, onClose }: { email: string; ui: HudProps['ui']; onClose: (refocus: boolean) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const id = useId();
  useEffect(() => {
    input.current?.focus();
    input.current?.select();
  }, []);
  return (
    <div className="hud-pop hud-fallback">
      <label className="sr-only" htmlFor={`${id}-input`}>
        {ui.email}
      </label>
      <input
        ref={input}
        id={`${id}-input`}
        className="hud-fallback__input"
        type="text"
        readOnly
        value={email}
        aria-describedby={`${id}-hint`}
        onFocus={(e) => e.currentTarget.select()}
        onBlur={() => onClose(false)}
        onKeyDown={(e) => {
          if (e.key === 'Escape') {
            e.preventDefault();
            onClose(true);
          }
        }}
      />
      <p id={`${id}-hint`} className="hud-fallback__hint">
        {ui.clipboardFallback}
      </p>
    </div>
  );
}

function MoreMenu({ id, ui, moreButton }: { id: string; ui: HudProps['ui']; moreButton: RefObject<HTMLButtonElement | null> }) {
  const menu = useRef<HTMLDivElement>(null);
  const motion = useStore($motion);

  const close = () => {
    closeOverlay();
    moreButton.current?.focus();
  };

  useEffect(() => {
    menu.current?.querySelector<HTMLElement>('button')?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeOverlay();
        moreButton.current?.focus();
      }
    };
    const onPointer = (e: Event) => {
      const target = e.target as Node | null;
      if (target && (menu.current?.contains(target) || moreButton.current?.contains(target))) return;
      closeOverlay();
      moreButton.current?.focus();
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('pointerdown', onPointer);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('pointerdown', onPointer);
    };
  }, [moreButton]);

  /** Focus trap: Tab / Shift+Tab cycle through the menu's items. */
  const trap = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    if (e.key !== 'Tab' || !menu.current) return;
    const items = [...menu.current.querySelectorAll<HTMLElement>('button, a[href], input')];
    if (items.length === 0) return;
    const at = items.indexOf(document.activeElement as HTMLElement);
    const next = e.shiftKey ? (at <= 0 ? items.length - 1 : at - 1) : at === items.length - 1 ? 0 : at + 1;
    e.preventDefault();
    items[next].focus();
  };

  const on = motion === 'on';
  return (
    <div id={id} ref={menu} className="hud-pop hud-menu" onKeyDown={trap}>
      <button
        type="button"
        className="hud-btn hud-btn--stone hud-menu__item"
        aria-pressed={on}
        onClick={() => {
          setMotion(on ? 'off' : 'on');
          close();
        }}
      >
        {on ? ui.motionOn : ui.motionOff}
      </button>
    </div>
  );
}

function HudBar({ name, contact, ui }: HudProps) {
  const [mounted, setMounted] = useState(false);
  const glanceInView = useStore($glanceInView);
  const overlay = useStore($openOverlay);
  const [announce, setAnnounce] = useState('');
  const [fallback, setFallback] = useState(false);
  const moreButton = useRef<HTMLButtonElement>(null);
  const emailButton = useRef<HTMLButtonElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const headerRef = useRef<HTMLElement>(null);
  /** Focus is inside the HUD (also true when the focused menu item was just removed). */
  const focusInside = useRef(false);
  const wasHidden = useRef(true);
  const menuId = `${useId()}-more`;

  useEffect(() => {
    setMounted(true);
    return () => clearTimeout(timer.current);
  }, []);

  // Before mount the markup matches the server (hidden); afterwards it follows the store.
  const hidden = !mounted || glanceInView;
  const menuOpen = mounted && !hidden && overlay === 'more';

  // Hiding the HUD (inert) while focus is in it would drop focus to <body>: move it to the Glance ▶ Start.
  useLayoutEffect(() => {
    const becameHidden = hidden && !wasHidden.current;
    wasHidden.current = hidden;
    if (!becameHidden) return;
    const active = document.activeElement;
    const lost = !active || active === document.body;
    if (headerRef.current?.contains(active) || (focusInside.current && lost)) {
      document.querySelector<HTMLElement>('#glance a')?.focus({ preventScroll: true });
    }
    focusInside.current = false;
  }, [hidden]);

  // Scrolling back to the Glance Card hides the HUD: close anything it has open.
  useEffect(() => {
    if (!hidden) return;
    setFallback(false);
    if ($openOverlay.get() === 'more') closeOverlay();
  }, [hidden]);

  const copy = async () => {
    try {
      if (!navigator.clipboard?.writeText) throw new Error('no clipboard');
      await navigator.clipboard.writeText(contact.email);
      setFallback(false);
      // Clear first, then set on the next tick, so a second copy within COPIED_MS is announced again.
      clearTimeout(timer.current);
      setAnnounce('');
      timer.current = setTimeout(() => {
        setAnnounce(ui.copied);
        timer.current = setTimeout(() => setAnnounce(''), COPIED_MS);
      }, 0);
    } catch {
      setFallback(true);
    }
  };

  return (
    <header
      ref={headerRef}
      className={hidden ? 'hud hud--hidden' : 'hud'}
      inert={hidden}
      onFocus={() => {
        focusInside.current = true;
      }}
      onBlur={(e) => {
        // Focus left the HUD (a removed element's blur doesn't count: the HUD may be hiding it).
        const next = e.relatedTarget as Node | null;
        if (next ? !e.currentTarget.contains(next) : (e.target as Node).isConnected) focusInside.current = false;
      }}
    >
      <div className="hud__inner">
        <div className="hud__id">
          <span className="hud__avatar">
            {/* lazy: React would otherwise emit an image preload that competes with the Glance portrait (LCP). */}
            <img src={AVATAR_SRC} width="36" height="36" alt="" loading="lazy" decoding="async" />
          </span>
          <span className="hud__name">{name}</span>
        </div>

        <div className="hud__controls">
          <a className="hud-btn hud-btn--gold" href={contact.resume} target="_blank" rel="noopener">
            {ui.resume}
            <NewTabIcon label={ui.opensInNewTab} />
          </a>

          <div className="hud__slot hud__slot--static">
            <button
              ref={emailButton}
              type="button"
              className="hud-btn hud-btn--stone hud-btn--icon"
              title={contact.email}
              onClick={copy}
            >
              <EnvelopeIcon />
              <span className="sr-only">{ui.email}</span>
            </button>
            {fallback && (
              <CopyFallback
                email={contact.email}
                ui={ui}
                onClose={(refocus) => {
                  setFallback(false);
                  if (refocus) emailButton.current?.focus();
                }}
              />
            )}
          </div>

          <a className="hud-btn hud-btn--stone hud-btn--icon" href={contact.linkedin} target="_blank" rel="noopener">
            <LettermarkIcon />
            <span className="sr-only">{ui.linkedin}</span>
            <NewTabIcon label={ui.opensInNewTab} />
          </a>

          <a className="hud-btn hud-btn--stone hud-btn--icon" href={contact.github} target="_blank" rel="noopener">
            <BracketsIcon />
            <span className="sr-only">{ui.github}</span>
            <NewTabIcon label={ui.opensInNewTab} />
          </a>

          <div className="hud__slot">
            <button
              ref={moreButton}
              type="button"
              className="hud-btn hud-btn--stone"
              aria-expanded={menuOpen}
              aria-controls={menuOpen ? menuId : undefined}
              onClick={() => {
                if (menuOpen) {
                  closeOverlay();
                  moreButton.current?.focus();
                } else openOverlay('more');
              }}
            >
              <span aria-hidden="true">⋯</span> {ui.more}
            </button>
            {menuOpen && <MoreMenu id={menuId} ui={ui} moreButton={moreButton} />}
          </div>
        </div>

        <p className="sr-only" role="status" aria-live="polite">
          {announce}
        </p>
      </div>
    </header>
  );
}

export default function Hud(props: HudProps) {
  return (
    <ErrorBoundary>
      <HudBar {...props} />
    </ErrorBoundary>
  );
}
