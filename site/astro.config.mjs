// Feature site for 4D for OCI: Astro + Starlight, static output for GitHub Pages.
// scripts/sync-content.mjs runs first (npm run build / dev) and writes src/generated/site.json,
// which says which repository documents exist; the sidebar shows only what is there.
import fs from 'node:fs';
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

const data = JSON.parse(fs.readFileSync(new URL('./src/generated/site.json', import.meta.url), 'utf8'));
const has = data.available;
const grammar = JSON.parse(fs.readFileSync(new URL('./src/grammars/4d.json', import.meta.url), 'utf8'));

// GitHub Pages serves a project site under /<repository>/. The Pages workflow passes the
// values actions/configure-pages reports; these defaults match them.
const site = process.env.SITE_ORIGIN || 'https://miyako.github.io';
const base = process.env.SITE_BASE || '/4d-plugin-4D-for-OCI';

// The repository documents, synced into docs/ by sync-content.mjs. A missing one would
// simply be absent, so each entry is unconditional but ordered.
const repoDocs = [
  { label: 'Project overview', key: 'project', slug: 'docs/project' },
  { label: 'Collections, iterators and tables', key: 'collections', slug: 'docs/collections' },
].filter((d) => has[d.key]);

export default defineConfig({
  site,
  base,
  trailingSlash: 'always',
  integrations: [
    starlight({
      title: '4D for OCI',
      description:
        'A modern clone of the 2004 4D for OCI plug-in: all 147 OCI* commands over the Oracle Call Interface — connections, statements, LOBs, NUMBER math, dates, refs, RAW, and object collections — on macOS and Windows.',
      logo: { src: './src/assets/logo.svg', alt: '' },
      favicon: '/favicon.svg',
      social: [{ icon: 'github', label: 'GitHub', href: data.github }],
      editLink: { baseUrl: `${data.github}/edit/main/site/` },
      lastUpdated: false,
      customCss: ['./src/styles/theme.css'],
      components: { Footer: './src/components/Footer.astro', Hero: './src/components/Hero.astro' },
      expressiveCode: {
        shiki: { langs: [grammar] },
        themes: ['github-dark-default', 'github-light-default'],
        styleOverrides: { borderRadius: '0.6rem', codeFontSize: '0.85rem' },
        defaultProps: { wrap: true },
      },
      head: [
        { tag: 'meta', attrs: { property: 'og:image', content: `${site}${base}/og.jpg` } },
        { tag: 'meta', attrs: { name: 'twitter:card', content: 'summary_large_image' } },
      ],
      sidebar: [
        {
          label: 'Product',
          items: [
            { label: 'Overview', link: '/' },
            { label: 'Command set', slug: 'features/commands' },
            { label: 'How it works', slug: 'features/architecture' },
            { label: 'Security', slug: 'features/security' },
            { label: 'Test project', slug: 'test-project' },
            { label: 'Download', slug: 'download' },
          ],
        },
        {
          label: 'Guide',
          items: [
            { label: 'Overview', slug: 'guide' },
            { label: 'Connecting', slug: 'guide/connecting' },
            { label: 'Statements and binds', slug: 'guide/statements' },
            { label: 'LOBs and objects', slug: 'guide/lobs' },
            { label: 'Errors', slug: 'guide/errors' },
          ],
        },
        {
          label: 'Reference',
          collapsed: true,
          items: [{ autogenerate: { directory: 'reference' } }],
        },
        {
          label: 'Docs',
          items: [
            { label: 'Documentation home', slug: 'docs' },
            ...repoDocs,
          ],
        },
      ],
    }),
  ],
});
