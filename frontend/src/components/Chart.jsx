import { useEffect, useRef } from 'react';
import { Chart, BarController, BarElement, CategoryScale, Legend, LineController, LineElement, LinearScale, PointElement, Tooltip } from 'chart.js';
import { useSettings } from '../settings.jsx';

Chart.register(BarController, BarElement, CategoryScale, Legend, LineController, LineElement, LinearScale, PointElement, Tooltip);

export default function ChartBox({ type, data, label, height = '20rem', horizontal = false }) {
  const { lang, theme, scale, reduceMotion, dyslexia } = useSettings();
  const canvas = useRef(null);
  useEffect(() => {
    const css = getComputedStyle(document.documentElement);
    const ink = css.getPropertyValue('--ink').trim(), grid = css.getPropertyValue('--line').trim();
    const rtl = lang === 'ur';
    Chart.defaults.color = ink;
    Chart.defaults.borderColor = grid;
    Chart.defaults.font.size = 13 * scale;
    Chart.defaults.font.family = css.getPropertyValue('--font').trim();
    const valueAxis = { beginAtZero: true, title: { display: true, text: 'PM2.5 (µg/m³)' } };
    const chart = new Chart(canvas.current, {
      type, data,
      options: {
        indexAxis: horizontal ? 'y' : 'x', maintainAspectRatio: false, animation: reduceMotion ? false : undefined,
        plugins: { legend: { display: data.datasets.length > 1, rtl, labels: { boxHeight: 2 } }, tooltip: { rtl, textDirection: rtl ? 'rtl' : 'ltr' } },
        scales: horizontal
          ? { x: { ...valueAxis, reverse: rtl }, y: { position: rtl ? 'right' : 'left', ticks: { autoSkip: false } } }
          : { x: { reverse: rtl, grid: { display: false } }, y: { ...valueAxis, position: rtl ? 'right' : 'left' } },
      },
    });
    return () => chart.destroy();
  }, [type, data, horizontal, lang, theme, scale, reduceMotion, dyslexia]);
  return <div className="chart" style={{ height }} dir="ltr"><canvas ref={canvas} role="img" aria-label={label} /></div>;
}
