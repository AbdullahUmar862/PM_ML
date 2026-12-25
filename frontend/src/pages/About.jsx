import { Legend } from '../components/Common.jsx';
import { useSettings } from '../settings.jsx';

export default function About() {
  const { t } = useSettings();
  const a = t.about;

  return (
    <div className="prose">
      <section className="card" aria-labelledby="what-h">
        <h2 id="what-h">{a.whatH}</h2>
        <p data-speak="">{a.what}</p>
        <Legend />
        <p className="note">{a.aqiNote}</p>
      </section>
      <section className="card" aria-labelledby="guide-h">
        <h2 id="guide-h">{a.guideH}</h2>
        <p>{a.guide}</p>
      </section>
      <section className="card" aria-labelledby="source-h">
        <h2 id="source-h">{a.sourcesH}</h2>
        <p>{a.sources}</p>
      </section>
      <section className="card" aria-labelledby="map-h">
        <h2 id="map-h">{a.mapH}</h2>
        <p>{a.map}</p>
      </section>
      <section className="card" aria-labelledby="safety-h">
        <h2 id="safety-h">{a.safetyH}</h2>
        <p>{a.safety}</p>
      </section>
      <section className="card" aria-labelledby="keys-h">
        <h2 id="keys-h">{a.keysH}</h2>
        <dl className="keys">{a.keys.map(([k, v]) => <div key={k}><dt><kbd dir="ltr">{k}</kbd></dt><dd>{v}</dd></div>)}</dl>
      </section>
      <section className="card" aria-labelledby="a11y-h">
        <h2 id="a11y-h">{a.a11yH}</h2>
        <p>{a.a11y}</p>
      </section>
      <section className="card" aria-labelledby="privacy-h">
        <h2 id="privacy-h">{a.privacyH}</h2>
        <p>{a.privacy}</p>
      </section>
    </div>
  );
}
