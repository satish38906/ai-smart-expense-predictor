import { useState } from 'react';
import { api } from '../api';
import { useAuth } from '../auth';
import { Alert, Badge, ConfirmModal, Empty, Field, Modal, PageHeader, Pagination, Spinner } from '../components/ui';
import { PAYMENT_METHODS, dateLabel, money, todayISO } from '../format';
import { useAsync } from '../useAsync';

const PER_PAGE = 10;
const blank = () => ({ description: '', amount: '', expense_date: todayISO(), payment_method: 'UPI', category_id: '' });

function ExpenseForm({ item, categories, onSaved, onClose }) {
  const editing = Boolean(item);
  const [form, setForm] = useState(
    editing
      ? { description: item.description, amount: String(item.amount), expense_date: item.expense_date.slice(0, 10),
          payment_method: item.payment_method, category_id: String(item.category_id) }
      : blank()
  );
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [busy, setBusy] = useState(false);
  const [suggestion, setSuggestion] = useState(null);
  const [suggesting, setSuggesting] = useState(false);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const validate = () => {
    const errs = {};
    if (form.description.trim().length < 2) errs.description = 'Description must be at least 2 characters';
    const amount = Number(form.amount);
    if (!form.amount || !Number.isFinite(amount) || amount <= 0) errs.amount = 'Enter an amount greater than 0';
    if (!form.expense_date) errs.expense_date = 'Choose a date';
    else if (form.expense_date > todayISO()) errs.expense_date = 'Date cannot be in the future';
    return errs;
  };

  const suggest = async () => {
    if (form.description.trim().length < 2) {
      setErrors({ ...errors, description: 'Type a description first' });
      return;
    }
    setSuggesting(true);
    try {
      setSuggestion(await api.post('/expenses/categorize', { description: form.description.trim() }));
    } catch (err) {
      setServerError(err.message);
    } finally {
      setSuggesting(false);
    }
  };

  const submit = async (e) => {
    e.preventDefault();
    const errs = validate();
    setErrors(errs);
    setServerError('');
    if (Object.keys(errs).length) return;

    const payload = {
      description: form.description.trim(),
      amount: Number(form.amount),
      expense_date: form.expense_date,
      payment_method: form.payment_method,
    };
    if (form.category_id) payload.category_id = Number(form.category_id);

    setBusy(true);
    try {
      const saved = editing ? await api.put(`/expenses/${item.id}`, payload) : await api.post('/expenses', payload);
      onSaved(saved);
    } catch (err) {
      setServerError(err.message);
      setErrors(err.details || {});
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      title={editing ? 'Edit expense' : 'Add expense'}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-light" onClick={onClose} disabled={busy}>Cancel</button>
          <button className="btn btn-primary" form="expense-form" disabled={busy}>
            {busy ? 'Saving…' : editing ? 'Save changes' : 'Add expense'}
          </button>
        </>
      }
    >
      <Alert>{serverError}</Alert>
      <form id="expense-form" onSubmit={submit} noValidate>
        <Field label="Description" error={errors.description}>
          <input className={`form-control ${errors.description ? 'is-invalid' : ''}`} value={form.description}
            onChange={set('description')} placeholder="e.g. Swiggy dinner" autoFocus />
        </Field>
        <div className="row">
          <div className="col-6">
            <Field label="Amount" error={errors.amount}>
              <input type="number" min="0" step="0.01" className={`form-control ${errors.amount ? 'is-invalid' : ''}`}
                value={form.amount} onChange={set('amount')} />
            </Field>
          </div>
          <div className="col-6">
            <Field label="Date" error={errors.expense_date}>
              <input type="date" max={todayISO()} className={`form-control ${errors.expense_date ? 'is-invalid' : ''}`}
                value={form.expense_date} onChange={set('expense_date')} />
            </Field>
          </div>
        </div>
        <div className="row">
          <div className="col-6">
            <Field label="Payment method" error={errors.payment_method}>
              <select className="form-select" value={form.payment_method} onChange={set('payment_method')}>
                {PAYMENT_METHODS.map((m) => <option key={m}>{m}</option>)}
              </select>
            </Field>
          </div>
          <div className="col-6">
            <Field label="Category" error={errors.category_id}>
              <select className="form-select" value={form.category_id} onChange={set('category_id')}>
                {!editing && <option value="">✦ Auto-detect (AI)</option>}
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </Field>
          </div>
        </div>

        <div className="d-flex align-items-center flex-wrap gap-2">
          <button type="button" className="btn btn-outline-primary btn-sm" onClick={suggest} disabled={suggesting}>
            {suggesting ? 'Thinking…' : '✦ Suggest category'}
          </button>
          {suggestion && (
            <span className="small">
              AI suggests <strong>{suggestion.category}</strong> ({Math.round(suggestion.confidence * 100)}%){' '}
              <button type="button" className="btn btn-link btn-sm p-0 align-baseline"
                onClick={() => setForm({ ...form, category_id: String(suggestion.category_id) })}>
                Use it
              </button>
            </span>
          )}
        </div>
        {!editing && !form.category_id && (
          <div className="form-text">The category will be detected automatically. You can correct it later.</div>
        )}
      </form>
    </Modal>
  );
}

export default function Expenses() {
  const { user } = useAuth();
  const cur = user.currency;
  const [filters, setFilters] = useState({ q: '', category_id: '', from: '', to: '' });
  const [applied, setApplied] = useState(filters);
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState(null); // null | 'new' | expense
  const [deleting, setDeleting] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [actionError, setActionError] = useState('');

  const cats = useAsync(() => api.get('/categories'), []);
  const list = useAsync(() => api.get('/expenses', { ...applied, page, per_page: PER_PAGE }), [applied, page]);

  const applyFilters = (e) => {
    e.preventDefault();
    setPage(1);
    setApplied(filters);
  };
  const clearFilters = () => {
    const empty = { q: '', category_id: '', from: '', to: '' };
    setFilters(empty);
    setApplied(empty);
    setPage(1);
  };

  const confirmDelete = async () => {
    setDeleteBusy(true);
    try {
      await api.del(`/expenses/${deleting.id}`);
      setDeleting(null);
      setNotice('Expense deleted');
      list.reload();
    } catch (err) {
      setActionError(err.message);
      setDeleting(null);
    } finally {
      setDeleteBusy(false);
    }
  };

  const data = list.data;
  return (
    <>
      <PageHeader title="Expenses" subtitle="Record, search and categorise your spending">
        <button className="btn btn-primary" onClick={() => setEditing('new')} disabled={!cats.data}>+ Add expense</button>
      </PageHeader>

      <Alert type="success" onClose={() => setNotice('')}>{notice}</Alert>
      <Alert onClose={() => setActionError('')}>{actionError}</Alert>

      <form className="card card-body mb-3" onSubmit={applyFilters}>
        <div className="row g-2 align-items-end">
          <div className="col-md-3">
            <label className="form-label small mb-1">Search</label>
            <input className="form-control" value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} placeholder="Description…" />
          </div>
          <div className="col-md-3">
            <label className="form-label small mb-1">Category</label>
            <select className="form-select" value={filters.category_id} onChange={(e) => setFilters({ ...filters, category_id: e.target.value })}>
              <option value="">All categories</option>
              {(cats.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div className="col-6 col-md-2">
            <label className="form-label small mb-1">From</label>
            <input type="date" className="form-control" value={filters.from} onChange={(e) => setFilters({ ...filters, from: e.target.value })} />
          </div>
          <div className="col-6 col-md-2">
            <label className="form-label small mb-1">To</label>
            <input type="date" className="form-control" value={filters.to} onChange={(e) => setFilters({ ...filters, to: e.target.value })} />
          </div>
          <div className="col-md-2 d-flex gap-2">
            <button className="btn btn-outline-primary flex-fill">Filter</button>
            <button type="button" className="btn btn-light" onClick={clearFilters}>Clear</button>
          </div>
        </div>
      </form>

      <div className="card">
        {list.loading ? (
          <Spinner label="Loading expenses…" />
        ) : list.error ? (
          <div className="p-3"><Alert>{list.error}</Alert></div>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table align-middle mb-0">
                <thead>
                  <tr><th>Date</th><th>Description</th><th>Category</th><th>Payment</th><th className="text-end">Amount</th><th /></tr>
                </thead>
                <tbody>
                  {data.items.map((x) => (
                    <tr key={x.id}>
                      <td className="text-nowrap">{dateLabel(x.expense_date)}</td>
                      <td>{x.description}</td>
                      <td>
                        <Badge tone="primary">{x.category}</Badge>{' '}
                        {x.category_source === 'ai' && <Badge tone="info">AI</Badge>}
                        {x.category_source === 'corrected' && (
                          <span title={`AI guessed ${x.ai_category}`}><Badge tone="warning">corrected</Badge></span>
                        )}
                      </td>
                      <td>{x.payment_method}</td>
                      <td className="text-end fw-medium">{money(x.amount, cur, 2)}</td>
                      <td className="text-end text-nowrap">
                        <button className="btn btn-sm btn-outline-secondary me-1" onClick={() => setEditing(x)}>Edit</button>
                        <button className="btn btn-sm btn-outline-danger" onClick={() => setDeleting(x)}>Delete</button>
                      </td>
                    </tr>
                  ))}
                  {!data.items.length && <tr><td colSpan={6}><Empty>No expenses found.</Empty></td></tr>}
                </tbody>
              </table>
            </div>
            <div className="card-body pt-0">
              <div className="text-end fw-medium mt-2">Total: {money(data.total_amount, cur, 2)}</div>
              <Pagination page={page} perPage={PER_PAGE} total={data.total} onChange={setPage} />
            </div>
          </>
        )}
      </div>

      {editing && cats.data && (
        <ExpenseForm
          item={editing === 'new' ? null : editing}
          categories={cats.data}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setNotice(editing === 'new' ? 'Expense added' : 'Expense updated');
            setEditing(null);
            list.reload();
          }}
        />
      )}
      {deleting && (
        <ConfirmModal
          busy={deleteBusy}
          message={`Delete "${deleting.description}" (${money(deleting.amount, cur, 2)})? This cannot be undone.`}
          onConfirm={confirmDelete}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  );
}
