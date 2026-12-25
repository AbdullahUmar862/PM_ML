# PM2.5 Pakistan: accessible dashboard (frontend)

React 18 + Leaflet + Chart.js, built from the project proposal (section 6.1).
**All values shown are SAMPLE data.** No model or ground measurement is involved yet.

## Run
    npm install
    npm run dev            # http://localhost:5173
    npm run build          # production build in dist/
    npm run build:single   # one self-contained HTML file in dist-single/

## Connect the FastAPI backend
Set `VITE_API_URL` (for example in `.env`) and restart. The frontend currently calls one endpoint:

    GET /history?days=30
    { "dates": ["2024-12-02", ...],
      "series": { "lahore": [ {"date": "2024-12-02", "pm25": 145.2}, ... ], ... } }

District ids, names and coordinates are in `src/data/api.js`. `series` must hold every id, with one row per date.
The API must allow the frontend's origin (CORS).
Still to add when the backend exists: `/map` raster tiles (replace `surfaceUrl()` in `MapView.jsx` with `L.tileLayer`)
and `/predict` (values at a clicked point).

## Design
Follows common weather and air-quality app patterns: large current reading, day strip, ranked city list,
bottom tabs on phones. The skyline behind the reading fades as PM2.5 rises (decorative; the number and label
carry the information). Accessibility tools: language and read-aloud are always in the header; the rest open
from the accessibility button there (Alt+Shift+A).

## Toolbar and WCAG mapping
| Feature | Criterion | Where |
|---|---|---|
| Text size 87.5% to 200% | 1.4.4 Resize text | Toolbar.jsx |
| Light, dark, high contrast | 1.4.3, 1.4.11 | styles.css |
| Colour-blind-safe scale plus shape, number, label | 1.4.1 Use of colour | data/aqi.js |
| Table view and chart tables | 1.1.1, 1.3.1 | Trends.jsx, Home.jsx |
| Read aloud and live announcements | 4.1.2, 4.1.3 | Toolbar.jsx, settings.jsx |
| Skip links, focus visible, keyboard map | 2.1.1, 2.4.1, 2.4.7 | App.jsx, MapView.jsx |
| English / Urdu with RTL | 3.1.1, 3.1.2 | i18n/strings.js |
| Dyslexia font and spacing | 1.4.12 Text spacing | styles.css |
| Reduce motion (also follows the OS setting) | 2.2.2 | settings.jsx |
| Reflow at 320 px | 1.4.10 | styles.css |
| Page titles and focus on navigation | 2.4.2, 2.4.3 | App.jsx |

## Nielsen heuristics
1. Status visibility: loading and error states, data date, announcements.
2. Real world match: plain-language advice, district names in both languages.
3. User control: pause, reset settings, stop reading.
4. Consistency: same toolbar, navigation and AQI legend style across pages.
5. Error prevention: unavailable actions are disabled.
6. Recognition over recall: visible legend and labelled navigation.
7. Flexibility: keyboard shortcuts, personas, CSV download.
8. Minimalist design: one primary reading, detail on other pages.
9. Error recovery: retry button, empty-search guidance.
10. Help: "Help and about" page.

## Testing
`python tests/a11y.py` (after `npm run build:single`): axe-core on 5 pages x 2 languages x 3 themes x table view on/off x 2 widths,
plus keyboard checks. Last run: 120 audits, 0 violations.
Map markers that sit close together are smaller targets than WCAG 2.2 AA asks for; the district
dropdown under the map offers the same action.

## Still to do by the team
- Test with NVDA or TalkBack, and listen to read-aloud (Urdu needs an installed Urdu voice).
- Have a native reader review the Urdu text, and a health source or supervisor review the advice text.
- Run the SUS test with 10 to 15 participants and the heuristic review.
- Confirm the map boundary treatment with your supervisor. The outline is from Natural Earth and the base map from
  OpenStreetMap; neither matches the official Survey of Pakistan map in disputed areas.

AQI: US EPA 24-hour PM2.5 breakpoints (2024). OpenStreetMap public tiles are for light use only.
