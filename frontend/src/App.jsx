import { useEffect, useRef, useState } from 'react';
import { ChartColumn, CircleHelp, HeartPulse, House, List, Map as MapIcon, Sparkles, Building2 } from 'lucide-react';
import MapPage from './pages/MapPage.jsx';
import Toolbar from './components/Toolbar.jsx';
import Home from './pages/Home.jsx';
import Trends from './pages/Trends.jsx';
import Data from './pages/Data.jsx';
import Predict from './pages/Predict.jsx';
import Models from './pages/Models.jsx';
import Datasets from './pages/Datasets.jsx';
import About from './pages/About.jsx';
import CityAnalysis from './pages/CityAnalysis.jsx';
import Health from './pages/Health.jsx';
import { useSettings } from './settings.jsx';
import { getHistory } from './data/api.js';

const PAGES = {
  home: Home,
  map: MapPage,
  trends: Trends,
  data: Data,
  predict: Predict,
  analysis: CityAnalysis,
  health: Health,
  about: About,
};
// Keep examiner/debug routes accessible via direct hash only (hidden from public navigation)
const HIDDEN_PAGES = {
  models: Models,
  datasets: Datasets,
};
const ICONS = {
  home: House,
  map: MapIcon,
  trends: ChartColumn,
  data: List,
  predict: Sparkles,
  analysis: Building2,
  health: HeartPulse,
  about: CircleHelp,
};
const STANDALONE_PAGES = new Set(['about', 'predict', 'models', 'datasets']);
const route = () => {
  const k = location.hash.slice(2);
  return PAGES[k] || HIDDEN_PAGES[k] ? k : 'home';
};

export default function App() {
  const { t } = useSettings();
  const [page, setPage] = useState(route);
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [selected, setSelected] = useState('lahore');
  const [day, setDay] = useState(null);
  const heading = useRef(null);
  const navigated = useRef(false);

  const load = () => {
    setFailed(false);
    getHistory().then((d) => { setData(d); setDay(d.dates.length - 1); }).catch(() => setFailed(true));
  };
  useEffect(load, []);
  useEffect(() => {
    const onHash = () => { navigated.current = true; setPage(route()); };
    addEventListener('hashchange', onHash);
    return () => removeEventListener('hashchange', onHash);
  }, []);
  const title = t[page].title;
  useEffect(() => { document.title = `${title} – ${t.appName}`; }, [title, t]);
  useEffect(() => { if (navigated.current) heading.current?.focus(); }, [page]);

  const jump = (id) => (e) => { e.preventDefault(); const el = document.getElementById(id); el.scrollIntoView(); el.querySelector('button')?.focus() ?? el.focus(); };
  const Page = PAGES[page] || HIDDEN_PAGES[page];

  return (
    <>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main').focus(); }}>{t.skipMain}</a>
      <a className="skip" href="#a11y-toolbar" onClick={jump('a11y-toolbar')}>{t.skipTools}</a>
      <header className="header">
        <p className="logo">{t.appName}</p>
        <nav aria-label={t.nav.label}>
          <ul>{Object.keys(PAGES).map((k) => {
            const Icon = ICONS[k];
            return <li key={k}><a href={`#/${k}`} aria-current={page === k ? 'page' : undefined}><Icon aria-hidden="true" /><span>{t.nav[k]}</span></a></li>;
          })}</ul>
        </nav>
        <Toolbar />
      </header>
      <main id="main" tabIndex={-1}>
        <h1 ref={heading} tabIndex={-1} className={page === 'home' ? 'sr-only' : undefined}>{title}</h1>
        {STANDALONE_PAGES.has(page) ? <Page />
          : failed ? <div role="alert" className="card"><p>{t.error}</p><button type="button" className="btn" onClick={load}>{t.retry}</button></div>
          : !data || day === null ? <p role="status">{t.loading}</p>
          : <Page data={data} selected={selected} setSelected={setSelected} day={day} setDay={setDay} />}
      </main>
    </>
  );
}
