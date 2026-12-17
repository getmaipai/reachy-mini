import Link from 'next/link';
import { Footer, InfoCards, Kit, Nav, Section, Sponsors } from '@maipai/docs-kit';
import { features, release, site } from '@/lib/site';

export const metadata = { title: site.name, description: features.hero.lead };

// The landing page is built from data: features.json (hero and feature cards) and
// content/release.json (the newest CHANGELOG section, written by scripts/sync-docs.ts).
export default function Page() {
  const h = features.hero;
  return (
    <Kit product={site.product}>
      <Nav site={site} />
      <div className="herobg">
        <div className="wrap h2c" style={{ gridTemplateColumns: '1fr' }}>
          <div>
            <div className="eyebrow">{h.eyebrow}</div>
            <h1>{h.title.before}<span className="hl">{h.title.hl}</span>{h.title.after}</h1>
            <p className="lead">{h.lead}</p>
            <p className="small">{h.small}</p>
            <div className="cta">
              <Link className="btn pri" href={features.cta.href}>{features.cta.label}</Link>
              <Link className="btn" href="/docs/user/compare">Compare</Link>
            </div>
          </div>
        </div>
      </div>
      <Section alt eyebrow="What it does" title={`What ${site.name} takes care of.`}>
        <InfoCards items={features.areas.map((a) => ({ title: a.name, text: a.card, tag: '' }))} />
      </Section>
      <Section eyebrow="Choose its AI" title="How it fits together.">
        <img
          src={`${process.env.DOCS_BASE_PATH ?? ''}/images/how-it-fits-together.svg`}
          alt="Reachy Mini has the MaiPai Agent and an optional Reachy Eyes board. The Agent connects to MaiPai Home, which works today, or to MaiPai Mini AI or your own AI, which are not available yet. Without the Agent, the stock robot uses cloud AI from Pollen."
          style={{ width: '100%', height: 'auto' }}
        />
      </Section>
      {release.bullets.length > 0 && (
        <Section eyebrow={`Latest release ${release.version}`} title="What is new." sub={release.date}>
          <ul className="sq">
            {release.bullets.map((b) => <li key={b}><span>{b}</span></li>)}
          </ul>
        </Section>
      )}
      <Sponsors />
      <Footer site={site} />
    </Kit>
  );
}
