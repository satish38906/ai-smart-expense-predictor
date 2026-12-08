import { useState } from 'react';
import { api } from '../api';
import { useAuth } from '../auth';
import { Alert, Badge, Empty, PageHeader, Spinner, StatCard } from '../components/ui';
import { money } from '../format';
import { useAsync } from '../useAsync';

const TONE = { high: 'danger', medium: 'warning', low: 'success' };

export default function Suggestions() {
  const { user } = useAuth();
  const cur = user.currency;
  const initial = useAsync(() => api.get('/suggestions'), []);
  const [generated, setGenerated] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const regenerate = async () => {
    setBusy(true);
    setError('');
    try {
      setGenerated(await api.post('/suggestions/generate'));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (initial.loading) return <Spinner label="Preparing your suggestions…" />;
  const data = generated || initial.data;
  const s = data?.summary;
  const fmt = (v) => money(v, cur);

  return (
    <>
      <PageHeader title="AI saving suggestions" subtitle="Personalised advice from your income, spending and budgets">
        <button className="btn btn-primary" onClick={regenerate} disabled={busy}>{busy ? 'Analysing…' : '✧ Refresh suggestions'}</button>
      </PageHeader>
      <Alert>{error || initial.error}</Alert>

      {s && (
        <div className="row g-3 mb-4">
          <div className="col-6 col-xl-3"><StatCard label="Avg monthly income" value={fmt(s.average_monthly_income)} tone="success" icon="↑" /></div>
          <div className="col-6 col-xl-3"><StatCard label="Avg monthly expense" value={fmt(s.average_monthly_expense)} tone="danger" icon="↓" /></div>
          <div className="col-6 col-xl-3">
            <StatCard label="Current monthly saving" value={fmt(s.current_monthly_saving)} tone="primary" icon="₹"
              hint={s.savings_rate_percent != null ? `${s.savings_rate_percent}% of income` : undefined} />
          </div>
          <div className="col-6 col-xl-3">
            <StatCard label={`Target saving (${s.savings_goal_percent}%)`} value={fmt(s.recommended_saving_target)} tone="info" icon="◎"
              hint={s.saving_gap > 0 ? `Gap: ${fmt(s.saving_gap)}` : 'Goal reached'} />
          </div>
        </div>
      )}

      <div className="row g-3">
        {data?.suggestions.map((x) => (
          <div className="col-md-6" key={x.id}>
            <div className={`card suggestion ${x.priority} h-100`}>
              <div className="card-body">
                <div className="d-flex justify-content-between align-items-start gap-2">
                  <h2 className="h6 fw-bold mb-1">{x.title}</h2>
                  <Badge tone={TONE[x.priority]}>{x.priority}</Badge>
                </div>
                <p className="mb-2 text-muted">{x.message}</p>
                <div className="d-flex flex-wrap gap-2 align-items-center">
                  {x.category && <Badge tone="primary">{x.category}</Badge>}
                  {x.potential_saving > 0 && <span className="small fw-medium text-success">Potential saving: {fmt(x.potential_saving)}</span>}
                </div>
              </div>
            </div>
          </div>
        ))}
        {!data?.suggestions.length && <div className="col-12"><Empty>No suggestions yet. Add income and expenses first.</Empty></div>}
      </div>
    </>
  );
}
