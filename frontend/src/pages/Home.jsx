import { useEffect, useRef } from 'react';
import { AirVent, AppWindow, Bike, ChevronRight, ShieldPlus } from 'lucide-react';
import Sky from '../components/Sky.jsx';
import { DataTable, Shape, CategoryTag } from '../components/Common.jsx';
import { useSettings } from '../settings.jsx';
import { aqi, category, CATEGORIES, WHO_24H } from '../data/aqi.js';
import { DISTRICTS } from '../data/api.js';
import { fill } from '../i18n/strings.js';

const LEVELS = { mask: [0, 0, 1, 2, 2, 2], windows: [0, 0, 1, 2, 2, 2], exercise: [0, 0, 1, 2, 3, 3], purifier: [0, 0, 1, 2, 2, 2] };
const ICONS = { mask: ShieldPlus, windows: AppWindow, exercise: Bike, purifier: AirVent };
const SHOWN = 14;

export default function Home({ data, selected, setSelected, day, setDay }) {
  const s = useSettings();
  const { t, persona, tableView } = s;
  const h = t.home;
  const strip = useRef(null);
  const series = data.series[selected] || data.series.lahore;
  const city = DISTRICTS.find((d) => d.id === selected) || DISTRICTS[0];
  const pt = series[day];
  const hasVal = pt && pt.pm25 !== null && pt.pm25 !== undefined;
  const pm = hasVal ? pt.pm25 : 0;
  const cat = hasVal ? category(pm) : CATEGORIES[0];
  const value = hasVal ? aqi(pm) : '—';
  const date = data.dates[day];
  const level = CATEGORIES.indexOf(cat);
  const advice = hasVal ? t.advice[persona][cat.id] : t.source.no_monitor;
  const start = Math.max(0, Math.min(day - SHOWN + 1, data.dates.length - SHOWN));
  const first = Math.max(start, data.dates.length - SHOWN);
  const days = series.map((p, i) => ({ ...p, i })).slice(day < first ? day : first);
  const ranked = DISTRICTS
    .map((d) => ({ ...d, pt: data.series[d.id]?.[day] }))
    .filter((d) => d.pt && d.pt.pm25 !== null && d.pt.pm25 !== undefined)
    .sort((a, b) => b.pt.pm25 - a.pt.pm25)
    .slice(0, 5);
  const srcLabel = t.source[pt?.source_type] || pt?.source_type || '';
  const speech = hasVal ? fill(h.speech, { city: s.name(city), date: s.date(date), pm, aqi: value, cat: t.cat[cat.id], advice }) : `${s.name(city)}: ${srcLabel}`;
  const weekday = (iso) => new Intl.DateTimeFormat(s.lang === 'ur' ? 'ur-PK' : 'en-GB', { weekday: 'short', timeZone: 'UTC' }).format(new Date(iso + 'T00:00:00Z'));

  useEffect(() => {
    const el = strip.current;
    if (el) el.scrollLeft = (s.lang === 'ur' ? -1 : 1) * el.scrollWidth;
  }, [s.lang, tableView, s.scale]);

  const pick = (i) => {
    setDay(i);
    const p = series[i];
    if (p.pm25 !== null && p.pm25 !== undefined) {
      s.announce(`${s.date(data.dates[i])}: AQI ${aqi(p.pm25)}, ${t.cat[category(p.pm25).id]}`);
    } else {
      s.announce(`${s.date(data.dates[i])}: ${t.source.unavailable}`);
    }
  };

  return (
    <>
      <section className={`hero sky-${cat.id}`} aria-labelledby="reading-h" data-speak={speech}>
        <div className="hero-text">
          <h2 id="reading-h">{s.name(city)}</h2>
          <p className="hero-date">{t.province[city.province]}<br />{s.date(date)}</p>
          <p style={{ marginTop: '0.25rem' }}>
            <span className={`badge ${pt?.source_type === 'measured' || pt?.source_type === 'live_atmosphere' ? 'badge-measured' : pt?.source_type === 'no_monitor' ? 'badge-warn' : 'badge-estimate'}`}>
              {srcLabel}
            </span>
          </p>
          <p className="aqi"><span className="num"><bdi>{value}</bdi></span>{hasVal && <span className="aqi-unit">{h.aqiShort}</span>}</p>
          {hasVal ? (
            <>
              <p className="verdict"><Shape cat={cat} size={26} /> {t.cat[cat.id]}</p>
              <p className="hero-pm">{h.pm} <bdi dir="ltr">{pm} {h.unit}</bdi></p>
              <p>{pm > WHO_24H ? fill(h.who, { x: (pm / WHO_24H).toFixed(1) }) : h.belowWho}</p>
            </>
          ) : (
            <p className="verdict">{t.source.no_monitor}</p>
          )}
        </div>
        <Sky pm={pm} />
      </section>

      <div className="columns">
        <section aria-labelledby="advice-h" className="block">
          <div className="block-head">
            <h2 id="advice-h">{h.whatToDo}</h2>
            <label className="select-inline"><span className="sr-only">{t.persona.label}</span>
              <select value={persona} onChange={(e) => s.set({ persona: e.target.value })}>
                {['general', 'parent', 'elderly', 'officer', 'researcher'].map((k) => <option key={k} value={k}>{t.persona[k]}</option>)}
              </select>
            </label>
          </div>
          <p className="advice">{advice}</p>
          {hasVal && (
            <ul className="actions">
              {Object.keys(LEVELS).map((k) => {
                const Icon = ICONS[k], l = LEVELS[k][level];
                return (
                  <li key={k} className={l ? 'act' : ''}>
                    <span className="act-icon" aria-hidden="true"><Icon /></span>
                    <span className="act-name">{t.actions[k].name}</span>
                    <strong>{t.actions[k].states[l]}</strong>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section aria-labelledby="rank-h" className="block">
          <div className="block-head"><h2 id="rank-h">{h.worst}</h2><a href="#/data">{h.all}</a></div>
          <ol className="list">
            {ranked.map((d) => (
              <li key={d.id}>
                <button type="button" onClick={() => { setSelected(d.id); scrollTo(0, 0); s.announce(fill(h.selected, { city: s.name(d), aqi: aqi(d.pt.pm25), cat: t.cat[category(d.pt.pm25).id] })); }}>
                  <span className="list-name"><strong>{s.name(d)}</strong><CategoryTag pm={d.pt.pm25} /></span>
                  <span className="list-val"><span className="sr-only">AQI </span>{aqi(d.pt.pm25)}</span>
                  <ChevronRight aria-hidden="true" className="chev" />
                </button>
              </li>
            ))}
          </ol>
        </section>
      </div>

      <section aria-labelledby="days-h" className="block">
        <h2 id="days-h">{h.recent}</h2>
        {tableView ? (
          <DataTable caption={fill(t.trends.line, { city: s.name(city) })} columns={[t.data.date, t.data.pm, t.data.aqi, t.data.category, 'Source']}
            rows={days.map((p) => [p.date, s.date(p.date), p.pm25 ?? '—', p.pm25 !== null ? aqi(p.pm25) : '—', p.pm25 !== null ? <CategoryTag pm={p.pm25} /> : '—', t.source[p.source_type] || p.source_type])} />
        ) : (
          <ul className="strip" ref={strip}>
            {days.map((p) => {
              const ok = p.pm25 !== null && p.pm25 !== undefined;
              return (
                <li key={p.date}>
                  <button type="button" aria-pressed={p.i === day} onClick={() => pick(p.i)}>
                    <span>{weekday(p.date)}</span>{' '}
                    <span className="strip-date"><bdi>{+p.date.slice(8)}</bdi></span>{' '}
                    {ok ? <Shape cat={category(p.pm25)} size={24} /> : <span>—</span>}
                    <strong>{ok ? aqi(p.pm25) : '—'}</strong>
                    {ok && <span className="sr-only">AQI, {t.cat[category(p.pm25).id]}</span>}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </>
  );
}
