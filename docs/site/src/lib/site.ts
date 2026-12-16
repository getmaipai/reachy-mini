import features from '../../features.json';
import release from '../../content/release.json';
import type { Area, SiteConfig } from '@maipai/docs-kit/types';

export const site: SiteConfig = {
  product: 'reachy-mini',
  name: 'MaiPai for Reachy Mini',
  repo: { user: 'getmaipai', repo: 'reachy-mini' },
  logo: { light: '/brand/logo-light.png', dark: '/brand/logo-dark.png' },
  docsHref: '/docs',
  getStartedHref: '/docs',
  sponsorHref: 'https://github.com/sponsors/JesseWebDotCom',
  legalHref: '/legal',
  aboutHref: '/about',
};

export const areas: Area[] = features.areas.map((a) => ({ slug: a.slug, title: a.name, line: a.card, icon: a.icon }));
export const docsAreaBase = '/docs';
export { features, release };
