# HCI & Accessibility Report

## 1. Preserved Accessibility Architecture (from `pm25-dashboard-v2-source.zip`)
The existing frontend achieved **0 axe-core violations across 120 automated audits** (5 pages × 2 languages × 3 themes × table view on/off × 2 widths). All features were preserved and extended across the new **Predict**, **Models**, and **Datasets** pages:

| Toolbar Control | Function | WCAG 2.1 Criterion |
|---|---|---|
| Text size (A− / A / A+) | Scales root typography & spacing from 87.5% to 200% | 1.4.4 Resize Text |
| Theme switcher | Light, Dark, and High Contrast (`#000`/`#fff`/`#ff0`) themes | 1.4.3 Contrast (Minimum), 1.4.11 Non-text Contrast |
| Colour-blind-safe palette | Viridis-style lightness-ordered scale + distinct SVG shapes + numerical AQI + text label | 1.4.1 Use of Colour |
| Text-to-speech & ARIA live | Reads `data-speak` summaries; announces state changes politely | 1.1.1 Non-text Content, 4.1.2 Name/Role/Value, 4.1.3 Status Messages |
| Keyboard navigation | Skip links, visible focus rings, `Alt+Shift+A` toolbar shortcut, `Esc` close, keyboard-operable Leaflet markers | 2.1.1 Keyboard, 2.4.1 Bypass Blocks, 2.4.7 Focus Visible |
| English / Urdu switch | Full bilingual interface & advice with RTL (`dir="rtl"`) layout and `Noto Nastaliq Urdu` font | 3.1.1 Language of Page, 3.1.2 Language of Parts |
| Dyslexia-friendly font | Switches English text to `OpenDyslexic` with increased letter/word/line spacing | 1.4.12 Text Spacing |
| Reduce motion | Pauses map animations & chart transitions; respects OS `prefers-reduced-motion` | 2.2.2 Pause, Stop, Hide |
| Table view toggle | Converts charts, maps, and SHAP bar plots into accessible semantic HTML tables with captions & scopes | 1.3.1 Info and Relationships |
| Personas | Tailored plain-language advice for General Public, Parent of Asthmatic Child, Older Adult, Environmental Officer, and Researcher | Nielsen H2 (Match with real world) |

## 2. Nielsen's Usability Heuristics Alignment
- **Visibility of system status:** Live loading states, explicit data dates, source badges (`Measured (OpenAQ)` vs `Model estimate`), out-of-domain warning banners.
- **Error prevention & recovery:** Form input validation bounds, optional AOD fallback notice, retry button on failed API calls, empty-search guidance.
- **Consistency & standards:** Shared US EPA May 2024 AQI legend, identical header/toolbar/table styling across all 8 views.
- **Accessibility persistence:** All toolbar preferences persist in `localStorage` under `pm25-a11y-settings`.

## 3. Manual HCI Evaluation Remaining for Team (Not Fabricated)
Per the approved proposal, the following require human participants / reviewers and cannot be automated or fabricated:
1. **System Usability Scale (SUS):** Conduct moderated task-based sessions with 10–15 participants (target mean SUS ≥ 70).
   - Recommended tasks: (a) Check Lahore AQI & advice for a parent of an asthmatic child; (b) Switch to Urdu RTL and enable High Contrast; (c) Compare XGBoost vs LightGBM spatial CV on Models page; (d) Load real features and run a PM2.5 prediction with SHAP explanation; (e) Toggle Table View on History page.
2. **Screen reader testing:** Verify flows with NVDA (Windows) and TalkBack (Android), including Urdu voice availability check.
3. **Native Urdu & clinical advice review:** Have a native Urdu speaker verify newly added Predict/Models/Datasets strings and a health reference/supervisor review persona health advice.
4. **Re-run automated axe-core script** (`frontend/tests/a11y.py`) extended to include the 3 new routes (`#/predict`, `#/models`, `#/datasets`).
