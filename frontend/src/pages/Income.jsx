import { useState } from 'react';
import { api } from '../api';
import { useAuth } from '../auth';
import { Alert, ConfirmModal, Empty, Field, Modal, PageHeader, Pagination, Spinner } from '../components/ui';
import { dateLabel, money, todayISO } from '../format';
import { useAsync } from '../useAsync';

const PER_PAGE = 10;

function IncomeForm({ item, onSaved, onClose }) {
  const editing = Boolean(item);
  const [form, setForm] = useState(
    editing
      ? { source: item.source, amount: String(item.amount), income_date: item.income_date.slice(0, 10), notes: item.notes || '' }
      : { source: '', amount: '', income_date: todayISO(), notes: '' }
  );
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (form.source.trim().length < 2) errs.source = 'Source must be at least 2 characters';
    const amount = Number(form.amount);
    if (!form.amount || !Number.isFinite(amount) || amount <= 0) errs.amount = 'Enter an amount greater than 0';
    if (!form.income_date) errs.income_date = 'Choose a date';
    else if (form.income_date > todayISO()) errs.income_date = 'Date cannot be in the future';
    setErrors(errs);
    setServerError('');
    if (Object.keys(errs).length) return;

    const payload = { source: form.source.trim(), amount, income_date: form.income_date, notes: form.notes.trim() || null };
    setBusy(true);
    try {
      editing ? await api.put(`/income/${item.id}`, payload) : await api.post('/income', payload);
      onSaved();
    } catch (err) {
      setServerError(err.message);
      setErrors(err.details || {});
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      title={editing ? 'Edit income' : 'Add income'}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-light" onClick={onClose} disabled={busy}>Cancel</button>
          <button className="btn btn-primary" form="income-form" disabled={busy}>{busy ? 'Saving…' : 'Save'}</button>
        </>
      }
    >
      <Alert>{serverError}</Alert>
      <form id="income-form" onSubmit={submit} noValidate>
        <Field label="Source" error={errors.source}>
          <input className={`form-control ${errors.source ? 'is-invalid' : ''}`} value={form.source} onChange={set('source')}
            placeholder="e.g. Salary, Freelance" autoFocus />
        </Field>
        <div className="row">
          <div className="col-6">
            <Field label="Amount" error={errors.amount}>
              <input type="number" min="0" step="0.01" className={`form-control ${errors.amount ? 'is-invalid' : ''}`}
                value={form.amount} onChange={set('amount')} />
            </Field>
          </div>
          <div className="col-6">
            <Field label="Date" error={errors.income_date}>
              <input type="date" max={todayISO()} className={`form-control ${errors.income_date ? 'is-invalid' : ''}`}
                value={form.income_date} onChange={set('income_date')} />
            </Field>
          </div>
        </div>
        <Field label="Notes (optional)" error={errors.notes}>
          <input className="form-control" value={form.notes} onChange={set('notes')} maxLength={255} />
        </Field>
      </form>
    </Modal>
  );
}

export default function Income() {
  const { user } = useAuth();
  const cur = user.currency;
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [actionError, setActionError] = useState('');
  const list = useAsync(() => api.get('/income', { page, per_page: PER_PAGE }), [page]);

  const confirmDelete = async () => {
    setDeleteBusy(true);
    try {
      await api.del(`/income/${deleting.id}`);
      setNotice('Income entry deleted');
      list.reload();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setDeleting(null);
      setDeleteBusy(false);
    }
  };

  const data = list.data;
  return (
    <>
      <PageHeader title="Income" subtitle="Track salary and other earnings">
        <button className="btn btn-primary" onClick={() => setEditing('new')}>+ Add income</button>
      </PageHeader>
      <Alert type="success" onClose={() => setNotice('')}>{notice}</Alert>
      <Alert onClose={() => setActionError('')}>{actionError}</Alert>

      <div className="card">
        {list.loading ? (
          <Spinner label="Loading income…" />
        ) : list.error ? (
          <div className="p-3"><Alert>{list.error}</Alert></div>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table align-middle mb-0">
                <thead><tr><th>Date</th><th>Source</th><th>Notes</th><th className="text-end">Amount</th><th /></tr></thead>
                <tbody>
                  {data.items.map((x) => (
                    <tr key={x.id}>
                      <td className="text-nowrap">{dateLabel(x.income_date)}</td>
                      <td>{x.source}</td>
                      <td className="text-muted">{x.notes}</td>
                      <td className="text-end fw-medium text-success">{money(x.amount, cur, 2)}</td>
                      <td className="text-end text-nowrap">
                        <button className="btn btn-sm btn-outline-secondary me-1" onClick={() => setEditing(x)}>Edit</button>
                        <button className="btn btn-sm btn-outline-danger" onClick={() => setDeleting(x)}>Delete</button>
                      </td>
                    </tr>
                  ))}
                  {!data.items.length && <tr><td colSpan={5}><Empty>No income recorded yet.</Empty></td></tr>}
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

      {editing && (
        <IncomeForm
          item={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setNotice(editing === 'new' ? 'Income added' : 'Income updated');
            setEditing(null);
            list.reload();
          }}
        />
      )}
      {deleting && (
        <ConfirmModal busy={deleteBusy} message={`Delete income "${deleting.source}" (${money(deleting.amount, cur, 2)})?`}
          onConfirm={confirmDelete} onClose={() => setDeleting(null)} />
      )}
    </>
  );
}
