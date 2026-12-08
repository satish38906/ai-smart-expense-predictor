import { useState } from 'react';
import { api } from '../api';
import { useAuth } from '../auth';
import { Alert, ConfirmModal, Empty, PageHeader, Spinner } from '../components/ui';
import { currentMonthISO, money } from '../format';
import { useAsync } from '../useAsync';

function BudgetBar({ b, label, cur, onDelete }) {
  const pct = Math.min(b.percent, 100);
  const tone = b.percent >= 100 ? 'danger' : b.percent >= 80 ? 'warning' : 'success';
  return (
    <div className="mb-3">
      <div className="d-flex justify-content-between align-items-center">
        <strong>{label}</strong>
        <span className="small">
          {money(b.spent, cur)} / {money(b.amount, cur)}{' '}
          <button className="btn btn-link btn-sm text-danger p-0 ms-2 align-baseline" onClick={() => onDelete(b)}>Remove</button>
        </span>
      </div>
      <div className="progress mt-1" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <div className={`progress-bar bg-${tone}`} style={{ width: `${pct}%` }} />
      </div>
      <div className={`small mt-1 text-${tone}`}>
        {b.percent >= 100 ? `Over budget by ${money(b.spent - b.amount, cur)}` : `${money(b.amount - b.spent, cur)} left (${b.percent}% used)`}
      </div>
    </div>
  );
}

export default function Budgets() {
  const { user } = useAuth();
  const cur = user.currency;
  const [month, setMonth] = useState(currentMonthISO());
  const cats = useAsync(() => api.get('/categories'), []);
  const budgets = useAsync(() => api.get('/budgets', { month }), [month]);

  const [form, setForm] = useState({ category_id: '', amount: '' });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [deleting, setDeleting] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    const errs = {};
    const amount = Number(form.amount);
    if (!month) errs.month = 'Choose a month';
    if (!form.amount || !Number.isFinite(amount) || amount <= 0) errs.amount = 'Enter an amount greater than 0';
    setErrors(errs);
    setError('');
    if (Object.keys(errs).length) return;

    setBusy(true);
    try {
      await api.put('/budgets', { month, amount, category_id: form.category_id ? Number(form.category_id) : null });
      setForm({ ...form, amount: '' });
      setNotice('Budget saved');
      budgets.reload();
    } catch (err) {
      setError(err.message);
      setErrors(err.details || {});
    } finally {
      setBusy(false);
    }
  };

  const confirmDelete = async () => {
    setDeleteBusy(true);
    try {
      await api.del(`/budgets/${deleting.id}`);
      setNotice('Budget removed');
      budgets.reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setDeleting(null);
      setDeleteBusy(false);
    }
  };

  const data = budgets.data;
  return (
    <>
      <PageHeader title="Monthly budgets" subtitle="Set an overall limit and per-category limits">
        <input type="month" className="form-control" value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} aria-label="Month" />
      </PageHeader>
      <Alert type="success" onClose={() => setNotice('')}>{notice}</Alert>
      <Alert onClose={() => setError('')}>{error}</Alert>

      <div className="row g-3">
        <div className="col-lg-4">
          <div className="card">
            <div className="card-header">Set a budget</div>
            <div className="card-body">
              <form onSubmit={submit} noValidate>
                <label className="form-label fw-medium">Applies to</label>
                <select className="form-select mb-3" value={form.category_id} onChange={(e) => setForm({ ...form, category_id: e.target.value })}>
                  <option value="">Overall monthly budget</option>
                  {(cats.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
                <label className="form-label fw-medium">Budget amount ({cur})</label>
                <input type="number" min="0" step="0.01" className={`form-control ${errors.amount ? 'is-invalid' : ''}`}
                  value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
                {errors.amount && <div className="invalid-feedback d-block">{errors.amount}</div>}
                <div className="form-text">Saving again for the same month and category updates the existing budget.</div>
                <button className="btn btn-primary mt-3" disabled={busy}>{busy ? 'Saving…' : 'Save budget'}</button>
              </form>
            </div>
          </div>
        </div>

        <div className="col-lg-8">
          <div className="card">
            <div className="card-header">Budget progress</div>
            <div className="card-body">
              {budgets.loading ? (
                <Spinner />
              ) : budgets.error ? (
                <Alert>{budgets.error}</Alert>
              ) : (
                <>
                  <div className="text-muted small mb-3">Total spent this month: {money(data.total_spent, cur)}</div>
                  {data.overall && <BudgetBar b={data.overall} label="Overall budget" cur={cur} onDelete={setDeleting} />}
                  {data.categories.map((b) => <BudgetBar key={b.id} b={b} label={b.category} cur={cur} onDelete={setDeleting} />)}
                  {!data.overall && !data.categories.length && <Empty>No budgets set for this month.</Empty>}
                </>
              )}
            </div>
          </div>
        </div>
      </div>

      {deleting && (
        <ConfirmModal busy={deleteBusy} confirmLabel="Remove"
          message={`Remove the ${deleting.category || 'overall'} budget?`} onConfirm={confirmDelete} onClose={() => setDeleting(null)} />
      )}
    </>
  );
}
