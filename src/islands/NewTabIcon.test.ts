/**
 * NewTabIcon (React) must render the same markup as NewTabNotice.astro (Story 2.5): the shared new-tab
 * pattern, one look and one screen-reader text in static components and islands alike.
 * Astro's scoped-style attributes (data-astro-cid-*) and self-closing spellings are normalised away.
 */
import { experimental_AstroContainer as AstroContainer } from 'astro/container';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import NewTabNotice from '../components/ui/NewTabNotice.astro';
import NewTabIcon from './NewTabIcon';

const LABEL = '(opens in a new tab)';

/** One token per tag (name + sorted attributes) or text run, ignoring data-astro-cid-* and whitespace between tags. */
function normalise(html: string): string[] {
  const tokens: string[] = [];
  const re = /<(\/?)([a-z][\w-]*)([^>]*?)(\/?)>|([^<]+)/gi;
  for (const m of html.matchAll(re)) {
    if (m[5] !== undefined) {
      if (m[5].trim()) tokens.push(`text:${m[5]}`);
      continue;
    }
    const [, close, tag, rawAttrs, selfClose] = m;
    if (close) {
      tokens.push(`</${tag}>`);
      continue;
    }
    const attrs = [...rawAttrs.matchAll(/([\w:-]+)(?:="([^"]*)")?/g)]
      .filter(([, name]) => !name.startsWith('data-astro-cid'))
      .map(([, name, value]) => `${name}=${value ?? ''}`)
      .sort();
    tokens.push(`<${tag} ${attrs.join(' ')}>`);
    if (selfClose) tokens.push(`</${tag}>`);
  }
  return tokens;
}

describe('NewTabIcon / NewTabNotice parity', () => {
  it('render the same svg and sr-only text', async () => {
    const container = await AstroContainer.create();
    const astro = await container.renderToString(NewTabNotice, { props: { label: LABEL } });
    const react = renderToStaticMarkup(createElement(NewTabIcon, { label: LABEL }));
    const a = normalise(astro.replace(/<style\b[\s\S]*?<\/style>/gi, ''));
    const b = normalise(react);
    expect(a.length).toBeGreaterThan(4);
    expect(b).toEqual(a);
    expect(react).toContain(`<span class="sr-only"> ${LABEL}</span>`);
    expect(react).toMatch(/<svg[^>]*aria-hidden="true"/);
  });
});
