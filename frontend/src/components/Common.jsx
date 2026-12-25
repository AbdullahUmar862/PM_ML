import { useSettings } from '../settings.jsx';
import { CATEGORIES, category, shapeSvg } from '../data/aqi.js';

export const Shape = ({ cat, size }) => {
  const { palette } = useSettings();
  return <span className="shape" dangerouslySetInnerHTML={{ __html: shapeSvg(cat, palette, size) }} />;
};

export const CategoryTag = ({ pm }) => {
  const { t } = useSettings();
  const cat = category(pm);
  return <span className="tag"><Shape cat={cat} size={16} /> {t.cat[cat.id]}</span>;
};

export function Legend() {
  const { t } = useSettings();
  return (
    <div className="legend">
      <h2 id="legend-h">{t.home.legend}</h2>
      <ul aria-labelledby="legend-h">
        {CATEGORIES.map((c) => (
          <li key={c.id}><Shape cat={c} size={16} /> <span>{t.cat[c.id]}</span>{' '}
            <bdi dir="ltr" className="range">{c.id === 'hazardous' ? `${c.cLo}+` : `${c.cLo}–${c.cHi}`}</bdi></li>
        ))}
      </ul>
    </div>
  );
}

export function DataTable({ caption, columns, rows }) {
  return (
    <div className="table-wrap" tabIndex={0} role="group" aria-label={caption}>
      <table>
        <caption>{caption}</caption>
        <thead><tr>{columns.map((c) => <th key={c} scope="col">{c}</th>)}</tr></thead>
        <tbody>{rows.map(([key, ...cells]) => (
          <tr key={key}>{cells.map((cell, i) => i === 0 ? <th key={i} scope="row">{cell}</th> : <td key={i}>{cell}</td>)}</tr>
        ))}</tbody>
      </table>
    </div>
  );
}
