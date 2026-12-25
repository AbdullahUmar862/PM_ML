import { useEffect, useRef, useState } from 'react';
import { Accessibility, BookOpen, Eye, Pause, Printer, RotateCcw, Square, Volume2, X } from 'lucide-react';
import { useSettings } from '../settings.jsx';

const SCALES = [0.875, 1, 1.125, 1.25, 1.5, 1.75, 2];

export default function Toolbar() {
  const { t, lang, scale, theme, palette, dyslexia, reduceMotion, tableView, wideSpacing, letterSpacing, underlineLinks, highlightLinks, readingGuide, readingMask, lineHeight, cursorSize, focusIndicators, highlightHeadings, grayscale, contentDensity, speechRate, persona, set, reset, announce } = useSettings();
  const x = t.tools;
  const [open, setOpen] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [paused, setPaused] = useState(false);
  const [note, setNote] = useState('');
  const opener = useRef(null);
  const panel = useRef(null);
  const canSpeak = 'speechSynthesis' in window;

  const stop = () => { if (canSpeak) speechSynthesis.cancel(); setSpeaking(false); setPaused(false); };
  const close = () => { setOpen(false); opener.current.focus(); };
  useEffect(() => { stop(); setNote(''); }, [lang]);
  useEffect(() => { if (open) panel.current.querySelector('button').focus(); }, [open]);
  useEffect(() => {
    if (!open) return;
    const outside = (e) => {
      if (!panel.current?.contains(e.target) && !opener.current?.contains(e.target)) close();
    };
    document.addEventListener('pointerdown', outside);
    return () => document.removeEventListener('pointerdown', outside);
  }, [open]);
  useEffect(() => {
    if (!open) return;
    const trap = (e) => {
      if (e.key !== 'Tab') return;
      const items = [...panel.current.querySelectorAll('button:not(:disabled), [href], input, select')];
      if (!items.length) return;
      const first = items[0], last = items.at(-1);
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', trap);
    return () => document.removeEventListener('keydown', trap);
  }, [open]);
  useEffect(() => {
    if (!readingGuide) return;
    const guide = document.createElement('div');
    guide.className = 'reading-guide';
    document.body.appendChild(guide);
    const move = (e) => { guide.style.top = `${e.clientY - 28}px`; };
    document.addEventListener('pointermove', move);
    return () => { document.removeEventListener('pointermove', move); guide.remove(); };
  }, [readingGuide]);
  useEffect(() => {
    if (!readingMask) return;
    const top = document.createElement('div');
    const bottom = document.createElement('div');
    top.className = 'reading-mask reading-mask-top';
    bottom.className = 'reading-mask reading-mask-bottom';
    document.body.append(top, bottom);
    const move = (e) => {
      const center = e.clientY;
      const height = Math.max(180, window.innerHeight * 0.24);
      const topHeight = Math.max(0, center - height / 2);
      const bottomTop = Math.min(window.innerHeight, center + height / 2);
      top.style.height = `${topHeight}px`;
      bottom.style.top = `${bottomTop}px`;
      bottom.style.bottom = 'auto';
      bottom.style.height = `${Math.max(0, window.innerHeight - bottomTop)}px`;
    };
    document.addEventListener('pointermove', move);
    return () => {
      document.removeEventListener('pointermove', move);
      top.remove();
      bottom.remove();
    };
  }, [readingMask]);
  useEffect(() => {
    const onKey = (e) => {
      if (e.altKey && e.shiftKey && e.code === 'KeyA') { e.preventDefault(); setOpen(true); }
      if (e.key === 'Escape') {
        stop();
        if (panel.current && !panel.current.hidden) close();
      }
    };
    addEventListener('keydown', onKey);
    return () => { removeEventListener('keydown', onKey); stop(); };
  }, []);

  // Reads whatever the current page marks with data-speak (value, category, advice, summaries).
  const speak = () => {
    const selected = window.getSelection()?.toString().trim();
    const parts = [...document.querySelectorAll('[data-speak]')].map((el) => el.dataset.speak || el.textContent);
    const text = selected || parts.join(' ') || document.querySelector('main').innerText;
    const voice = speechSynthesis.getVoices().find((v) => v.lang.toLowerCase().startsWith(lang));
    if (lang === 'ur' && !voice) { setNote(x.noVoice); announce(x.noVoice); return; }
    setNote('');
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang === 'ur' ? 'ur-PK' : 'en-GB';
    u.rate = speechRate;
    if (voice) u.voice = voice;
    u.onend = u.onerror = () => { setSpeaking(false); setPaused(false); };
    speechSynthesis.speak(u);
    setSpeaking(true);
    setPaused(false);
  };
  const togglePause = () => {
    if (!canSpeak || !speaking) return;
    if (paused) {
      speechSynthesis.resume();
      setPaused(false);
      announce(x.resumeSpeech);
    } else {
      speechSynthesis.pause();
      setPaused(true);
      announce(x.pauseSpeech);
    }
  };

  const Switch = ({ id, on, label, onToggle }) => (
    <button type="button" id={`tool-${id}`} role="switch" aria-checked={on} className="switch-row"
      onClick={() => { onToggle(); announce(`${label}: ${on ? x.off : x.on}`); }}>
      <span>{label}</span><span className="switch" aria-hidden="true" />
    </button>
  );
  const step = (dir) => {
    const next = SCALES[Math.min(SCALES.length - 1, Math.max(0, SCALES.indexOf(scale) + dir))];
    set({ scale: next }); announce(`${x.textSize}: ${Math.round(next * 100)}%`);
  };
  const preset = (id) => {
    const presets = {
      clear: {},
      lowVision: { scale: 1.5, theme: 'contrast', underlineLinks: true, cursorSize: 'large' },
      reading: { scale: 1.125, dyslexia: true, wideSpacing: true, lineHeight: 'loose', readingGuide: true },
      calm: { reduceMotion: true, tableView: false, readingGuide: false },
      focus: { reduceMotion: true, focusIndicators: true, highlightHeadings: true, contentDensity: 'compact', grayscale: false },
    };
    set(presets[id]);
    announce(x.presetApplied);
  };

  return (
    <div id="a11y-toolbar" className="toolbar" role="group" aria-label={x.label}>
      <button type="button" className="chip" lang={lang === 'en' ? 'ur' : 'en'} aria-label={x.langLabel}
        onClick={() => set({ lang: lang === 'en' ? 'ur' : 'en' })}>{x.lang}</button>
      {canSpeak && (
        <button type="button" className="chip icon" aria-label={speaking ? x.stop : x.speak} title={speaking ? x.stop : x.speak} onClick={speaking ? stop : speak}>
          {speaking ? <Square aria-hidden="true" /> : <Volume2 aria-hidden="true" />}
        </button>
      )}
      {canSpeak && speaking && (
        <button type="button" className="chip icon" aria-label={paused ? x.resumeSpeech : x.pauseSpeech} title={paused ? x.resumeSpeech : x.pauseSpeech} onClick={togglePause}>
          {paused ? <Volume2 aria-hidden="true" /> : <Pause aria-hidden="true" />}
        </button>
      )}
      <button ref={opener} type="button" className="chip icon" aria-label={x.open} title={x.open} aria-expanded={open} aria-controls="tools" onClick={() => setOpen(!open)}>
        <Accessibility aria-hidden="true" />
      </button>
      {note && <p className="voice-note">{note}</p>}

      {/* Switch is called as a function so React keeps the same DOM node and focus is not lost. */}
      <div id="tools" ref={panel} className="panel" hidden={!open} role="dialog" aria-modal="true" aria-labelledby="panel-h" aria-describedby="panel-desc">
        <div className="panel-head">
          <div>
            <h2 id="panel-h">{x.open}</h2>
            <p id="panel-desc" className="panel-desc">{x.panelDesc}</p>
          </div>
          <button type="button" className="chip icon" aria-label={x.close} onClick={close}><X aria-hidden="true" /></button>
        </div>
        <fieldset className="tool-section">
          <legend>{x.quickProfiles}</legend>
          <div className="profile-grid">
            <button type="button" onClick={() => preset('lowVision')}><strong>{x.profileLowVision}</strong><span>{x.profileLowVisionDesc}</span></button>
            <button type="button" onClick={() => preset('reading')}><strong>{x.profileReading}</strong><span>{x.profileReadingDesc}</span></button>
            <button type="button" onClick={() => preset('calm')}><strong>{x.profileCalm}</strong><span>{x.profileCalmDesc}</span></button>
            <button type="button" onClick={() => preset('focus')}><strong>{x.profileFocus}</strong><span>{x.profileFocusDesc}</span></button>
          </div>
        </fieldset>
        <fieldset className="tool-section">
          <legend>{x.vision}</legend>
        <p className="panel-label" id="size-h">{x.textSize} <bdi dir="ltr">{Math.round(scale * 100)}%</bdi></p>
        <div className="segments" role="group" aria-labelledby="size-h">
          <button type="button" aria-label={`A− ${x.smaller}`} disabled={scale === SCALES[0]} onClick={() => step(-1)}>A−</button>
          <button type="button" aria-label={`A ${x.normal}`} onClick={() => { set({ scale: 1 }); announce(x.normal); }}>A</button>
          <button type="button" aria-label={`A+ ${x.larger}`} disabled={scale === SCALES.at(-1)} onClick={() => step(1)}>A+</button>
        </div>
        <p className="panel-label" id="theme-h">{x.theme}</p>
        <div className="segments" role="group" aria-labelledby="theme-h">
          {['light', 'dark', 'contrast'].map((k) => (
            <button key={k} type="button" aria-pressed={theme === k} onClick={() => set({ theme: k })}>{x[k]}</button>
          ))}
        </div>
        {Switch({ id: 'palette', on: palette === 'safe', label: x.palette, onToggle: () => set({ palette: palette === 'safe' ? 'standard' : 'safe' }) })}
        {Switch({ id: 'dyslexia', on: dyslexia, label: x.dyslexia, onToggle: () => set({ dyslexia: !dyslexia }) })}
        {Switch({ id: 'grayscale', on: grayscale, label: x.grayscale, onToggle: () => set({ grayscale: !grayscale }) })}
        {Switch({ id: 'focusIndicators', on: focusIndicators, label: x.focusIndicators, onToggle: () => set({ focusIndicators: !focusIndicators }) })}
        {Switch({ id: 'highlightHeadings', on: highlightHeadings, label: x.highlightHeadings, onToggle: () => set({ highlightHeadings: !highlightHeadings }) })}
        </fieldset>
        <fieldset className="tool-section">
          <legend>{x.reading}</legend>
        {Switch({ id: 'reduceMotion', on: reduceMotion, label: x.motion, onToggle: () => set({ reduceMotion: !reduceMotion }) })}
        {Switch({ id: 'tableView', on: tableView, label: x.table, onToggle: () => set({ tableView: !tableView }) })}
        {Switch({ id: 'wideSpacing', on: wideSpacing, label: x.wideSpacing, onToggle: () => set({ wideSpacing: !wideSpacing }) })}
        <p className="panel-label" id="letter-h">{x.letterSpacing}</p>
        <div className="segments" role="group" aria-labelledby="letter-h">
          {['normal', 'relaxed', 'loose'].map((k) => (
            <button key={k} type="button" aria-pressed={letterSpacing === k} onClick={() => set({ letterSpacing: k })}>{x[k]}</button>
          ))}
        </div>
        {Switch({ id: 'underlineLinks', on: underlineLinks, label: x.underlineLinks, onToggle: () => set({ underlineLinks: !underlineLinks }) })}
        {Switch({ id: 'highlightLinks', on: highlightLinks, label: x.highlightLinks, onToggle: () => set({ highlightLinks: !highlightLinks }) })}
        {Switch({ id: 'readingGuide', on: readingGuide, label: x.readingGuide, onToggle: () => set({ readingGuide: !readingGuide }) })}
        {Switch({ id: 'readingMask', on: readingMask, label: x.readingMask, onToggle: () => set({ readingMask: !readingMask }) })}
        <p className="panel-label" id="line-h">{x.lineHeight}</p>
        <div className="segments" role="group" aria-labelledby="line-h">
          {['normal', 'relaxed', 'loose'].map((k) => (
            <button key={k} type="button" aria-pressed={lineHeight === k} onClick={() => set({ lineHeight: k })}>{x[k]}</button>
          ))}
        </div>
        <p className="panel-label" id="cursor-h">{x.cursorSize}</p>
        <div className="segments" role="group" aria-labelledby="cursor-h">
          {['normal', 'large'].map((k) => (
            <button key={k} type="button" aria-pressed={cursorSize === k} onClick={() => set({ cursorSize: k })}>{x[k]}</button>
          ))}
        </div>
        <p className="panel-label" id="density-h">{x.contentDensity}</p>
        <div className="segments" role="group" aria-labelledby="density-h">
          {['comfortable', 'compact'].map((k) => (
            <button key={k} type="button" aria-pressed={contentDensity === k} onClick={() => set({ contentDensity: k })}>{x[k]}</button>
          ))}
        </div>
        <p className="panel-label" id="speech-h">{x.speechRate} <bdi dir="ltr">{speechRate.toFixed(1)}×</bdi></p>
        <input id="speech-h" className="range-control" type="range" min="0.7" max="1.5" step="0.1" value={speechRate}
          aria-label={x.speechRate} onChange={(e) => set({ speechRate: Number(e.target.value) })} />
        </fieldset>
        <fieldset className="tool-section">
          <legend>{x.personalization}</legend>
          <label className="persona-field" htmlFor="persona-select">{t.persona.label}
            <select id="persona-select" value={persona} onChange={(e) => { set({ persona: e.target.value }); announce(`${t.persona.label}: ${t.persona[e.target.value]}`); }}>
              {['general', 'parent', 'elderly', 'officer', 'researcher'].map((k) => <option key={k} value={k}>{t.persona[k]}</option>)}
            </select>
          </label>
        </fieldset>
        <fieldset className="tool-section">
          <legend>{x.quickActions}</legend>
        <div className="tool-actions">
          <button type="button" className="tool-action" onClick={() => window.print()}><Printer aria-hidden="true" /><span>{x.print}</span></button>
          <button type="button" className="tool-action" onClick={() => { document.getElementById('main')?.focus(); announce(x.focusMain); }}><Eye aria-hidden="true" /><span>{x.focusMain}</span></button>
          <button type="button" className="tool-action" onClick={() => speak()} disabled={!canSpeak}><BookOpen aria-hidden="true" /><span>{x.readSelected}</span></button>
        </div>
        </fieldset>
        <button type="button" className="reset-btn" onClick={() => { reset(); announce(x.resetDone); }}><RotateCcw aria-hidden="true" />{x.reset}</button>
      </div>
    </div>
  );
}
