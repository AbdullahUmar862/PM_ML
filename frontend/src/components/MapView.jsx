import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import outline from '../data/pakistan.json';
import { useSettings } from '../settings.jsx';
import { aqi, category, shapeSvg } from '../data/aqi.js';

const BOUNDS = [[23.5, 60.8], [37.2, 77.9]];
const polys = outline.geometry.type === 'Polygon' ? [outline.geometry.coordinates] : outline.geometry.coordinates;
const mercY = (lat) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360));
const mercLat = (y) => ((2 * Math.atan(Math.exp(y)) - Math.PI / 2) * 180) / Math.PI;

// Inverse-distance surface clipped to the outline. A stand-in for the model's 1 km raster tiles (/map).
function surfaceUrl(points, palette) {
  const [[s, w], [n, e]] = BOUNDS;
  const W = 340, H = 340, top = mercY(n), bottom = mercY(s);
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  const g = canvas.getContext('2d');
  g.beginPath();
  polys.forEach((poly) => poly.forEach((ring) => ring.forEach(([lon, lat], i) => {
    const x = ((lon - w) / (e - w)) * W, y = ((top - mercY(lat)) / (top - bottom)) * H;
    if (i) g.lineTo(x, y); else g.moveTo(x, y);
  })));
  g.clip();
  for (let y = 0; y < H; y += 4) {
    const lat = mercLat(top - ((y + 2) / H) * (top - bottom));
    for (let x = 0; x < W; x += 4) {
      const lon = w + ((x + 2) / W) * (e - w);
      let sum = 0, weight = 0;
      for (const p of points) {
        const k = 1 / (((p.lat - lat) ** 2 + (p.lon - lon) ** 2) ** 1.5 + 0.05);
        sum += k * p.pm; weight += k;
      }
      g.fillStyle = category(sum / weight)[palette];
      g.fillRect(x, y, 4, 4);
    }
  }
  return canvas.toDataURL();
}

export default function MapView({ points, selected, onSelect, showSurface }) {
  const { t, lang, palette, reduceMotion, name } = useSettings();
  const el = useRef(null);
  const ref = useRef({ markers: {} });
  const select = useRef(onSelect);
  select.current = onSelect;

  useEffect(() => {
    const animate = !reduceMotion;
    const map = L.map(el.current, { zoomAnimation: animate, fadeAnimation: animate, markerZoomAnimation: animate, inertia: animate, scrollWheelZoom: false, zoomSnap: 0.25 });
    map.fitBounds(BOUNDS);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 12, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);
    L.geoJSON(outline, { interactive: false, style: { className: 'outline', weight: 2, fill: false } }).addTo(map);
    const resize = new ResizeObserver(() => map.invalidateSize());
    resize.observe(el.current);
    ref.current = { map, markers: {}, surface: null };
    return () => { resize.disconnect(); map.remove(); };
  }, [reduceMotion]);

  useEffect(() => {
    const { map, markers } = ref.current;
    el.current.setAttribute('aria-label', t.home.mapLabel);
    points.forEach((p) => {
      const cat = category(p.pm), value = aqi(p.pm), on = p.id === selected;
      const label = `${name(p)}: AQI ${value}, ${t.cat[cat.id]}`;
      const icon = L.divIcon({
        className: `pin${on ? ' pin-on' : ''}`, iconSize: [44, 44], iconAnchor: [22, 22],
        html: `${shapeSvg(cat, palette, 36)}<b style="color:${cat.ink}">${value}</b>`,
      });
      let m = markers[p.id];
      if (!m) {
        m = markers[p.id] = L.marker([p.lat, p.lon], { icon, keyboard: true }).addTo(map);
        m.on('click', () => select.current(p.id));
        m.bindTooltip('', { direction: 'top', offset: [0, -18] });
        m.bindPopup('');
      }
      // Update the existing element instead of replacing the icon, so keyboard focus survives.
      const node = m.getElement();
      node.innerHTML = icon.options.html;
      node.classList.toggle('pin-on', on);
      node.setAttribute('role', 'button');
      node.setAttribute('aria-label', label);
      node.setAttribute('aria-pressed', on);
      node.onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation(); select.current(p.id); } };
      node.onfocus = () => m.openTooltip();
      node.onblur = () => m.closeTooltip();
      m.setZIndexOffset(on ? 1000 : 0);
      m.setTooltipContent(`<span dir="${lang === 'ur' ? 'rtl' : 'ltr'}">${label}</span>`);
      m.setPopupContent(
        `<strong>${name(p)}</strong><br>PM2.5: ${p.pm.toFixed(1)} µg/m³<br>AQI ${value}<br>${t.cat[cat.id]}<br>${t.source[p.source_type] || p.source_type}`
      );
    });
  }, [points, selected, palette, lang, reduceMotion]);

  useEffect(() => {
    if (ref.current.surface) {
      ref.current.surface.remove();
      ref.current.surface = null;
    }
  }, [points, palette, showSurface, reduceMotion]);

  // Map geography is never mirrored, even in the right-to-left layout.
  return <div ref={el} className="map" dir="ltr" role="region" />;
}
