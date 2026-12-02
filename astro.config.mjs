// @ts-check
import { defineConfig } from 'astro/config';
import react from '@astrojs/react';

/**
 * `client:afterpaint` (src/lib/client-after-paint.ts): hydrate /next's React islands after load + first
 * paint, keeping React off the Glance portrait's LCP path (Story 2.5).
 */
/** @type {import('astro').AstroIntegration} */
const afterPaintDirective = {
  name: 'fabline:client-after-paint',
  hooks: {
    'astro:config:setup': ({ addClientDirective }) => {
      addClientDirective({ name: 'afterpaint', entrypoint: './src/lib/client-after-paint.ts' });
    },
  },
};

// Static output only: no adapter, no server (AD-10, Epic 1).
export default defineConfig({
  // Absolute URLs for /next's canonical, Open Graph and Twitter tags (Story 2.6); changes no output by itself.
  site: 'https://snehaislam.vercel.app',
  output: 'static',
  integrations: [react(), afterPaintDirective],
  vite: {
    build: {
      // Never inline assets: every bundled asset (scripts, images, fonts, small CSS)
      // is emitted as a separate /_astro/* file. This keeps the <Analytics /> script
      // out of the built HTML (it is still loaded, as one external file).
      assetsInlineLimit: 0,
    },
  },
});
