import { useEffect, useMemo, useState } from 'react';
import ChartBox from '../components/Chart.jsx';
import { DataTable } from '../components/Common.jsx';
import { useSettings } from '../settings.jsx';
import { figureUrl, getModelPerformance } from '../data/api.js';

const SCHEMES = [
  ['LOCO_Spatial', 'loco'],
  ['LOSO_Spatial', 'loso'],
  ['Proposal_Test2024', 'test24'],
  ['Proposal_Val2023', 'val23'],
  ['Forward_Time', 'fwd'],
  ['Random_10Fold', 'rand10'],
];

export default function Models() {
  const s = useSettings();
  const { t, tableView, theme } = s;
  const m = t.models;
  const [ev, setEv] = useState(null);
  const [err, setErr] = useState('');
  const [scheme, setScheme] = useState('LOCO_Spatial');

  useEffect(() => {
    getModelPerformance().then(setEv).catch((e) => setErr(String(e.message || e)));
  }, []);

  const compChart = useMemo(() => {
    if (!ev) return null;
    const names = Object.keys(ev.results_f14);
    const barCol = { light: '#2a788e', dark: '#60a5fa', contrast: '#ffff00' }[theme];
    return {
      labels: names,
      datasets: [{
        label: `R² (${scheme})`,
        data: names.map((n) => ev.results_f14[n][scheme]?.R2 ?? 0),
        backgroundColor: names.map((n) => n === ev.best_model ? '#22a884' : barCol),
        borderColor: theme === 'light' ? '#14202b' : '#fff',
        borderWidth: 1,
        borderRadius: 4,
      }],
    };
  }, [ev, scheme, theme]);

  const shapChart = useMemo(() => {
    if (!ev?.shap_global) return null;
    const col = { light: '#414487', dark: '#93c5fd', contrast: '#00ffff' }[theme];
    return {
      labels: ev.shap_global.map((x) => x.feature),
      datasets: [{
        label: 'Share of |SHAP| (%)',
        data: ev.shap_global.map((x) => x.share_pct),
        backgroundColor: col,
        borderColor: theme === 'light' ? '#14202b' : '#fff',
        borderWidth: 1,
        borderRadius: 4,
      }],
    };
  }, [ev, theme]);

  if (err) return <div role="alert" className="warn-box">{err}</div>;
  if (!ev) return <p role="status">{t.loading}</p>;

  const rows = Object.keys(ev.results_f14).map((name) => {
    const r = ev.results_f14[name][scheme];
    return [name, name === ev.best_model ? `${name} ★` : name, r.n, r.R2, r.RMSE, r.MAE, r.Bias, r.Spearman ?? '—'];
  });

  return (
    <div className="prose">
      <section className="block" aria-labelledby="mod-h">
        <div className="block-head">
          <h2 id="mod-h">{m.compH}</h2>
          <span className="badge badge-measured">{m.bestLabel}: {ev.best_model}</span>
        </div>
        <p className="note">{m.intro}</p>
        <p className="note">
          <strong>n = {ev.n_train_aod.toLocaleString()}</strong> (AOD-present clean rows, 14 features) · Conformal 90% interval multiplier: <bdi dir="ltr">×/÷ {ev.conformal_90_interval.multiplier}</bdi>
        </p>

        <div className="tabs" role="group" aria-label={m.schemeLabel}>
          {SCHEMES.map(([key, lk]) => (
            <button key={key} type="button" aria-pressed={scheme === key} onClick={() => setScheme(key)}>{m[lk]}</button>
          ))}
        </div>

        <DataTable caption={`${m.compH} — ${scheme}`} columns={['Model', 'n', 'R²', 'RMSE (µg/m³)', 'MAE (µg/m³)', 'Bias (MBE)', 'Spearman']} rows={rows} />
        {!tableView && compChart && (
          <div style={{ marginTop: '1rem' }}>
            <ChartBox type="bar" data={compChart} label={`${m.compH} (${scheme})`} height="19rem" />
          </div>
        )}
      </section>

      <section className="block" aria-labelledby="shap-g-h">
        <h2 id="shap-g-h">{m.shapH} ({ev.shap_model})</h2>
        {tableView ? (
          <DataTable caption={m.shapH} columns={['Feature', 'Mean |SHAP|', 'Share (%)', 'Mean SHAP']}
            rows={ev.shap_global.map((x) => [x.feature, x.feature, x.mean_abs_shap, `${x.share_pct}%`, x.mean_shap])} />
        ) : (
          <>
            {shapChart && <ChartBox type="bar" data={shapChart} label={m.shapH} height="22rem" horizontal />}
            <details><summary>{t.trends.showTable}</summary>
              <DataTable caption={m.shapH} columns={['Feature', 'Mean |SHAP|', 'Share (%)', 'Mean SHAP']}
                rows={ev.shap_global.map((x) => [x.feature, x.feature, x.mean_abs_shap, `${x.share_pct}%`, x.mean_shap])} />
            </details>
          </>
        )}
      </section>

      <section className="block" aria-labelledby="q-h">
        <h2 id="q-h">{m.quettaH}</h2>
        <p className="note">{m.quettaNote}</p>
        <DataTable caption={m.quettaH} columns={['Model', 'n', 'R²', 'RMSE', 'MAE', 'Bias', 'Spearman']}
          rows={Object.entries(ev.quetta_external_validation).map(([k, r]) => [k, k, r.n, r.R2, r.RMSE, r.MAE, r.Bias, r.Spearman ?? '—'])} />
      </section>

      <section className="block" aria-labelledby="fig-h">
        <h2 id="fig-h">{m.figH}</h2>
        <div className="fig-grid">
          {[
            ['model_comparison.png', 'Model comparison across spatial, temporal, and random CV schemes'],
            ['shap_summary.png', `SHAP beeswarm summary plot (${ev.shap_model})`],
            ['actual_vs_predicted_loco.png', `Actual vs Predicted — Leave-One-City-Out Spatial CV (${ev.best_model})`],
            ['actual_vs_predicted_test2024.png', `Actual vs Predicted — Independent Temporal Test 2024 (${ev.best_model})`],
            ['residuals_loco.png', `Residuals & Bias Distribution — LOCO Spatial CV (${ev.best_model})`],
            ['loco_by_city.png', 'Leave-One-City-Out R² by held-out city'],
          ].map(([file, cap]) => (
            <figure className="fig-card" key={file}>
              <img src={figureUrl(file)} alt={cap} loading="lazy" />
              <figcaption>{cap}</figcaption>
            </figure>
          ))}
        </div>
      </section>
    </div>
  );
}
