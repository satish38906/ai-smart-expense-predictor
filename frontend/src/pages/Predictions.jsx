import { useState } from 'react';
import { Bar, Line } from 'react-chartjs-2';
import { api } from '../api';
import { useAuth } from '../auth';
import { Alert, Badge, Empty, PageHeader, Spinner } from '../components/ui';
import { money, monthLabel } from '../format';
import { useAsync } from '../useAsync';

const MODEL_NAMES = {
  moving_average: 'Moving average',
  linear_trend: 'Linear Regression (trend)',
  random_forest: 'Random Forest',
  run_rate: 'Current-month run rate',
};
const CONFIDENCE_TONE = { high: 'success', medium: 'warning', low: 'secondary' };

export default function Predictions() {
  const { user } = useAuth();
  const cur = user.currency;
  const initial = useAsync(() => api.get('/predictions'), []);
  const [generated, setGenerated] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const generate = async () => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await api.post('/predictions/generate');
      setGenerated(result);
      setNotice(result.ready ? 'Prediction generated and saved.' : '');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (initial.loading) return <Spinner label="Analysing your expense history…" />;
  const data = generated || initial.data;
  const fmt = (v, d = 0) => money(v, cur, d);

  return (
    <>
      <PageHeader title="AI expense prediction" subtitle="Forecast based on your actual spending history">
        <button className="btn btn-primary" onClick={generate} disabled={busy}>
          {busy ? 'Generating…' : '✦ Generate & save prediction'}
        </button>
      </PageHeader>
      <Alert>{error || initial.error}</Alert>
      <Alert type="success" onClose={() => setNotice('')}>{notice}</Alert>

      {!data?.ready ? (
        <div className="card"><div className="card-body"><Empty>{data?.message || 'Add expenses to start forecasting.'}</Empty></div></div>
      ) : (
        <>
          <div className="row g-3 mb-3">
            <div className="col-md-4">
              <div className="card h-100"><div className="card-body">
                <div className="text-muted small">Predicted for {monthLabel(data.next_month.month)}</div>
                <div className="display-6 fw-bold">{fmt(data.next_month.amount)}</div>
                {data.forecasts.length > 1 && (
                  <div className="small text-muted mt-2">
                    {data.forecasts.slice(0, -1).map((f) => `${monthLabel(f.month)}: ${fmt(f.amount)}`).join(' · ')}
                  </div>
                )}
              </div></div>
            </div>
            <div className="col-md-4">
              <div className="card h-100"><div className="card-body">
                <div className="text-muted small">Model used (best on backtest)</div>
                <div className="fs-5 fw-semibold">{MODEL_NAMES[data.model] || data.model}</div>
                <Badge tone={CONFIDENCE_TONE[data.confidence]}>{data.confidence} confidence</Badge>
              </div></div>
            </div>
            <div className="col-md-4">
              <div className="card h-100"><div className="card-body">
                <div className="text-muted small">Average error on past months</div>
                <div className="fs-5 fw-semibold">{data.mae != null ? fmt(data.mae) : 'n/a'}</div>
                <div className="small text-muted">{data.history_months} complete month(s) of history</div>
              </div></div>
            </div>
          </div>
          {data.message && <Alert type="info">{data.message}</Alert>}

          <div className="row g-3 mb-3">
            <div className="col-lg-7">
              <div className="card h-100">
                <div className="card-header">History and forecast</div>
                <div className="card-body">
                  <div className="chart-box tall">
                    <Line
                      data={(() => {
                        const labels = [...data.history.map((h) => h.month), ...data.forecasts.map((f) => f.month)];
                        const actual = [...data.history.map((h) => h.amount), ...data.forecasts.map(() => null)];
                        const predicted = [...data.history.map(() => null), ...data.forecasts.map((f) => f.amount)];
                        if (data.history.length) predicted[data.history.length - 1] = data.history[data.history.length - 1].amount;
                        return {
                          labels: labels.map(monthLabel),
                          datasets: [
                            { label: 'Actual', data: actual, borderColor: '#4f46e5', backgroundColor: '#4f46e5', tension: 0.3 },
                            { label: 'Forecast', data: predicted, borderColor: '#f59e0b', backgroundColor: '#f59e0b', borderDash: [6, 4], tension: 0.3 },
                          ],
                        };
                      })()}
                      options={{
                        spanGaps: false,
                        plugins: { tooltip: { callbacks: { label: (c) => ` ${c.dataset.label}: ${fmt(c.parsed.y)}` } } },
                        scales: { y: { beginAtZero: true, ticks: { callback: (v) => fmt(v) } } },
                      }}
                    />
                  </div>
                </div>
              </div>
            </div>
            <div className="col-lg-5">
              <div className="card h-100">
                <div className="card-header">Actual vs predicted (backtest)</div>
                <div className="card-body">
                  {data.backtest.length ? (
                    <div className="chart-box tall">
                      <Bar
                        data={{
                          labels: data.backtest.map((b) => monthLabel(b.month)),
                          datasets: [
                            { label: 'Actual', data: data.backtest.map((b) => b.actual), backgroundColor: '#4f46e5', borderRadius: 4 },
                            { label: 'Predicted', data: data.backtest.map((b) => b.predicted), backgroundColor: '#f59e0b', borderRadius: 4 },
                          ],
                        }}
                        options={{
                          plugins: { tooltip: { callbacks: { label: (c) => ` ${c.dataset.label}: ${fmt(c.parsed.y)}` } } },
                          scales: { y: { beginAtZero: true, ticks: { callback: (v) => fmt(v) } } },
                        }}
                      />
                    </div>
                  ) : (
                    <Empty>At least 4 complete months are needed to compare predictions with actual spending.</Empty>
                  )}
                  <div className="small text-muted mt-2">
                    Each bar pair shows what the model would have predicted using only the months before it.
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">Saved predictions vs what actually happened</div>
            <div className="table-responsive">
              <table className="table mb-0 align-middle">
                <thead><tr><th>Month</th><th className="text-end">Predicted</th><th className="text-end">Actual</th><th className="text-end">Difference</th><th /></tr></thead>
                <tbody>
                  {data.saved_comparison.map((r) => {
                    const diff = r.actual - r.predicted;
                    return (
                      <tr key={r.month}>
                        <td>{monthLabel(r.month)}</td>
                        <td className="text-end">{fmt(r.predicted)}</td>
                        <td className="text-end">{fmt(r.actual)}</td>
                        <td className={`text-end ${r.in_progress ? 'text-muted' : diff > 0 ? 'text-danger' : 'text-success'}`}>
                          {r.in_progress ? '—' : `${diff > 0 ? '+' : ''}${fmt(diff)}`}
                        </td>
                        <td>{r.in_progress && <Badge tone="info">in progress / upcoming</Badge>}</td>
                      </tr>
                    );
                  })}
                  {!data.saved_comparison.length && (
                    <tr><td colSpan={5}><Empty>Click “Generate &amp; save prediction” to store a prediction. It will be compared with real spending once the month is over.</Empty></td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </>
  );
}
