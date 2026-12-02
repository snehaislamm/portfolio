import { describe, expect, it } from 'vitest';
import profile from '../content/profile.json';
import { buildSeo } from './seo';

const SITE = new URL('https://snehaislam.vercel.app');

describe('buildSeo (Story 2.6)', () => {
  const seo = buildSeo(profile.profile, SITE);

  it('takes its strings from content', () => {
    expect(seo.title).toBe(profile.profile.pageTitle);
    expect(seo.description).toBe(profile.profile.metaDescription.text);
    expect(seo.siteName).toBe(profile.profile.name);
    expect(seo.image.alt).toBe(profile.profile.portraitAlt);
  });

  it('builds absolute URLs from site', () => {
    expect(seo.canonical).toBe('https://snehaislam.vercel.app/');
    expect(seo.image.url).toBe('https://snehaislam.vercel.app/og/sneha-og.jpg');
    expect([seo.image.width, seo.image.height]).toEqual([1200, 630]);
  });

  it('throws without site', () => {
    expect(() => buildSeo(profile.profile, undefined)).toThrow(/site/);
  });
});
