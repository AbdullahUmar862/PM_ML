import { createContext, useContext, useEffect, useState } from 'react';
import { STRINGS } from './i18n/strings.js';

const KEY = 'pm25-a11y-settings';
const media = (q) => typeof matchMedia === 'function' && matchMedia(q).matches;
const defaults = () => ({
  lang: 'en',
  scale: 1,
  theme: media('(prefers-contrast: more)') ? 'contrast' : media('(prefers-color-scheme: dark)') ? 'dark' : 'light',
  palette: 'safe',
  dyslexia: false,
  reduceMotion: media('(prefers-reduced-motion: reduce)'),
  tableView: false,
  wideSpacing: false,
  letterSpacing: 'normal',
  underlineLinks: false,
  highlightLinks: false,
  readingGuide: false,
  readingMask: false,
  lineHeight: 'normal',
  cursorSize: 'normal',
  focusIndicators: false,
  highlightHeadings: false,
  grayscale: false,
  contentDensity: 'comfortable',
  speechRate: 1,
  persona: 'general',
});
function load() {
  try { return { ...defaults(), ...JSON.parse(localStorage.getItem(KEY) || '{}') }; }
  catch { return defaults(); }
}

const Ctx = createContext(null);
export const useSettings = () => useContext(Ctx);

export function SettingsProvider({ children }) {
  const [s, setS] = useState(load);
  const [message, setMessage] = useState('');
  const t = STRINGS[s.lang] ?? STRINGS.en;

  useEffect(() => {
    const el = document.documentElement;
    el.lang = s.lang;
    el.dir = s.lang === 'ur' ? 'rtl' : 'ltr';
    el.dataset.theme = s.theme;
    el.dataset.dyslexia = s.dyslexia;
    el.dataset.motion = s.reduceMotion ? 'reduce' : 'full';
    el.dataset.wideSpacing = s.wideSpacing;
    el.dataset.letterSpacing = s.letterSpacing;
    el.dataset.underlineLinks = s.underlineLinks;
    el.dataset.highlightLinks = s.highlightLinks;
    el.dataset.readingGuide = s.readingGuide;
    el.dataset.readingMask = s.readingMask;
    el.dataset.lineHeight = s.lineHeight;
    el.dataset.cursorSize = s.cursorSize;
    el.dataset.focusIndicators = s.focusIndicators;
    el.dataset.highlightHeadings = s.highlightHeadings;
    el.dataset.grayscale = s.grayscale;
    el.dataset.density = s.contentDensity;
    el.style.fontSize = `${s.scale * 100}%`;
    try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* storage blocked: settings last this visit only */ }
  }, [s]);

  const set = (patch) => setS((old) => ({ ...old, ...patch }));
  const reset = () => setS(defaults());
  // Clear first so that an identical message is announced again.
  const announce = (text) => { setMessage(''); setTimeout(() => setMessage(text), 50); };
  const name = (d) => (s.lang === 'ur' ? d.ur : d.en);
  const date = (iso) => new Intl.DateTimeFormat(s.lang === 'ur' ? 'ur-PK-u-nu-latn' : 'en-GB',
    { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(iso + 'T00:00:00Z'));

  return (
    <Ctx.Provider value={{ ...s, t, set, reset, announce, name, date }}>
      {children}
      <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">{message}</div>
    </Ctx.Provider>
  );
}
