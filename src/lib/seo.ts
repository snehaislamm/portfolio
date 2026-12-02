/**
 * Link-preview and search tags (Story 2.6). `Base.astro` renders these only when a page passes `seo`;
 * `/` (legacy) passes nothing until the Story 3.11 cutover, so its output stays byte-identical.
 * Every URL is absolute, built from `site` in astro.config.mjs. Strings come from content (AD-2).
 */

/** The OG image written by tools/images.py (public/og/sneha-og.jpg). */
export const OG_IMAGE = { path: '/og/sneha-og.jpg', width: 1200, height: 630 } as const;

export interface Seo {
  title: string;
  description: string;
  canonical: string;
  siteName: string;
  image: { url: string; width: number; height: number; alt: string };
}

interface SeoProfile {
  name: string;
  pageTitle: string;
  portraitAlt: string;
  metaDescription: { text: string };
}

/** The `seo` prop for the home page. Throws if `site` is not set, since relative preview URLs are useless. */
export function buildSeo(profile: SeoProfile, site: URL | undefined): Seo {
  if (!site) throw new Error('`site` must be set in astro.config.mjs for absolute preview URLs');
  return {
    title: profile.pageTitle,
    description: profile.metaDescription.text,
    canonical: new URL('/', site).href,
    siteName: profile.name,
    image: {
      url: new URL(OG_IMAGE.path, site).href,
      width: OG_IMAGE.width,
      height: OG_IMAGE.height,
      alt: profile.portraitAlt,
    },
  };
}
