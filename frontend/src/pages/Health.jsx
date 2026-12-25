import { AlertTriangle } from 'lucide-react';
import { useSettings } from '../settings.jsx';
import { aqi, category } from '../data/aqi.js';
import { DISTRICTS } from '../data/api.js';

export default function Health({ data, selected, day }) {
  const s = useSettings();
  const { t } = s;
  const city = DISTRICTS.find((d) => d.id === selected) || DISTRICTS[0];
  const pt = data.series[selected]?.[day];
  const pm = pt?.pm25;
  const cat = pm != null ? category(pm) : null;
  const h = t.healthPage;

  return (
    <section className="block" aria-labelledby="health-h">
      <div className="block-head">
        <h2 id="health-h">{t.health.title}</h2>
        {pm != null && <span className="badge badge-warn">AQI {aqi(pm)}</span>}
      </div>
      {pm != null ? (
        <div className="warn-box">
          <strong><AlertTriangle aria-hidden="true" /> {h.alert} {s.name(city)}:</strong>{' '}
          PM2.5 {pm} µg/m³ ({t.cat[cat.id]}). {h.source}: {t.source[pt.source_type] || pt.source_type}.
        </div>
      ) : (
        <p className="note">{h.noReading}</p>
      )}
      <h3>{h.generalH}</h3>
      <p>{pm != null ? t.advice.general[cat.id] : h.unavailableAdvice}</p>
      <h3>{h.sensitiveH}</h3>
      <p>{h.sensitive}</p>
      <h3>{h.precautionsH}</h3>
      <ul>
        {h.precautions.map((item) => <li key={item}>{item}</li>)}
      </ul>
      <p className="note"><strong>{h.medicalLabel}:</strong> {h.medical}</p>
    </section>
  );
}
