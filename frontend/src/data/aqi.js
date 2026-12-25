// US EPA 24-hour PM2.5 AQI breakpoints (revision effective May 2024).
// `palette.safe` = lightness-ordered (viridis-style) scale; `palette.standard` = official EPA hues.
export const CATEGORIES = [
  { id: 'good',      cLo: 0,     cHi: 9.0,   iLo: 0,   iHi: 50,  safe: '#fde725', standard: '#00e400', ink: '#000000', shape: 'circle' },
  { id: 'moderate',  cLo: 9.1,   cHi: 35.4,  iLo: 51,  iHi: 100, safe: '#7ad151', standard: '#ffff00', ink: '#000000', shape: 'square' },
  { id: 'sensitive', cLo: 35.5,  cHi: 55.4,  iLo: 101, iHi: 150, safe: '#22a884', standard: '#ff7e00', ink: '#000000', shape: 'triangle' },
  { id: 'unhealthy', cLo: 55.5,  cHi: 125.4, iLo: 151, iHi: 200, safe: '#2a788e', standard: '#d60000', ink: '#ffffff', shape: 'diamond' },
  { id: 'very',      cLo: 125.5, cHi: 225.4, iLo: 201, iHi: 300, safe: '#414487', standard: '#8f3f97', ink: '#ffffff', shape: 'pentagon' },
  { id: 'hazardous', cLo: 225.5, cHi: 325.4, iLo: 301, iHi: 500, safe: '#440154', standard: '#7e0023', ink: '#ffffff', shape: 'star' },
];
export const WHO_24H = 15;

const trunc = (v) => Math.floor(v * 10 + 1e-6) / 10;
export function category(pm) {
  const v = trunc(pm);
  return CATEGORIES.find((c) => v <= c.cHi) ?? CATEGORIES[CATEGORIES.length - 1];
}
export function aqi(pm) {
  const v = trunc(pm);
  const c = category(v);
  return Math.min(500, Math.round(((c.iHi - c.iLo) / (c.cHi - c.cLo)) * (v - c.cLo) + c.iLo));
}

const PATHS = {
  circle: '<circle cx="12" cy="12" r="10"/>',
  square: '<rect x="3" y="3" width="18" height="18"/>',
  triangle: '<path d="M12 1.5 23 21.5H1Z"/>',
  diamond: '<path d="M12 1 23 12 12 23 1 12Z"/>',
  pentagon: '<path d="M12 1.5 22.5 9.2 18.5 21.8H5.5L1.5 9.2Z"/>',
  star: '<path d="m12 .8 3.2 6.9 7.5.9-5.5 5.2 1.4 7.4L12 17.5l-6.6 3.7 1.4-7.4L1.3 8.6l7.5-.9Z"/>',
};
// Shape + number + label: colour is never the only cue (WCAG 1.4.1).
export const shapeSvg = (cat, palette, size = 20) =>
  `<svg width="${size}" height="${size}" viewBox="-1 -1 26 26" aria-hidden="true" focusable="false" fill="${cat[palette]}" stroke="#111" stroke-width="1.6">${PATHS[cat.shape]}</svg>`;
