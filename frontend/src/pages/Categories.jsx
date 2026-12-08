import { useState } from 'react';
import { api } from '../api';
import { Alert, Badge, ConfirmModal, PageHeader, Spinner } from '../components/ui';
import { useAsync } from '../useAsync';

export default function Categories() {
  const list = useAsync(() => api.get('/categories'), []);
  const [name, setName] = useState('');
  const [nameError, setNameError] = useState('');
  const [adding, setAdding] = useState(false);
  const [editId, setEditId] = useState(null);
  const [editName, setEditName] = useState('');
  const [editError, setEditError] = useState('');
  const [deleting, setDeleting] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const checkName = (value) => (value.trim().length < 2 ? 'Name must be at least 2 characters' : value.trim().length > 40 ? 'Name is too long (max 40)' : '');

  const add = async (e) => {
    e.preventDefault();
    const msg = checkName(name);
    setNameError(msg);
    if (msg) return;
    setAdding(true);
    try {
      await api.post('/categories', { name: name.trim() });
      setName('');
      setNotice('Category added');
      list.reload();
    } catch (err) {
      setNameError(err.details?.name || err.message);
    } finally {
      setAdding(false);
    }
  };

  const saveEdit = async (id) => {
    const msg = checkName(editName);
    setEditError(msg);
    if (msg) return;
    try {
      await api.put(`/categories/${id}`, { name: editName.trim() });
      setEditId(null);
      setNotice('Category renamed');
      list.reload();
    } catch (err) {
      setEditError(err.details?.name || err.message);
    }
  };

  const confirmDelete = async () => {
    setDeleteBusy(true);
    try {
      await api.del(`/categories/${deleting.id}`);
      setNotice('Category deleted');
      list.reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setDeleting(null);
      setDeleteBusy(false);
    }
  };

  const defaults = (list.data || []).filter((c) => c.is_default);
  const custom = (list.data || []).filter((c) => !c.is_default);

  return (
    <>
      <PageHeader title="Categories" subtitle="Default categories are shared; create your own for anything else" />
      <Alert type="success" onClose={() => setNotice('')}>{notice}</Alert>
      <Alert onClose={() => setError('')}>{error}</Alert>

      <div className="row g-3">
        <div className="col-lg-5">
          <div className="card">
            <div className="card-header">Add a custom category</div>
            <div className="card-body">
              <form onSubmit={add} noValidate>
                <input className={`form-control ${nameError ? 'is-invalid' : ''}`} value={name} placeholder="e.g. Pets, Education"
                  onChange={(e) => setName(e.target.value)} maxLength={40} />
                {nameError && <div className="invalid-feedback d-block">{nameError}</div>}
                <button className="btn btn-primary mt-3" disabled={adding}>{adding ? 'Adding…' : 'Add category'}</button>
              </form>
            </div>
          </div>
          <div className="card mt-3">
            <div className="card-header">Default categories</div>
            <div className="card-body">
              {list.loading ? (
                <Spinner />
              ) : (
                <div className="d-flex flex-wrap gap-2">
                  {defaults.map((c) => <Badge key={c.id} tone="secondary">{c.name}</Badge>)}
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="col-lg-7">
          <div className="card">
            <div className="card-header">Your custom categories</div>
            {list.loading ? (
              <Spinner />
            ) : list.error ? (
              <div className="p-3"><Alert>{list.error}</Alert></div>
            ) : (
              <ul className="list-group list-group-flush">
                {custom.map((c) => (
                  <li key={c.id} className="list-group-item d-flex align-items-center gap-2">
                    {editId === c.id ? (
                      <>
                        <div className="flex-fill">
                          <input className={`form-control form-control-sm ${editError ? 'is-invalid' : ''}`} value={editName}
                            onChange={(e) => setEditName(e.target.value)} autoFocus />
                          {editError && <div className="invalid-feedback d-block">{editError}</div>}
                        </div>
                        <button className="btn btn-sm btn-primary" onClick={() => saveEdit(c.id)}>Save</button>
                        <button className="btn btn-sm btn-light" onClick={() => setEditId(null)}>Cancel</button>
                      </>
                    ) : (
                      <>
                        <span className="flex-fill">{c.name}</span>
                        <button className="btn btn-sm btn-outline-secondary"
                          onClick={() => { setEditId(c.id); setEditName(c.name); setEditError(''); }}>Rename</button>
                        <button className="btn btn-sm btn-outline-danger" onClick={() => setDeleting(c)}>Delete</button>
                      </>
                    )}
                  </li>
                ))}
                {!custom.length && <li className="list-group-item text-muted">You have not created any custom categories.</li>}
              </ul>
            )}
          </div>
        </div>
      </div>

      {deleting && (
        <ConfirmModal busy={deleteBusy} message={`Delete the category "${deleting.name}"?`}
          onConfirm={confirmDelete} onClose={() => setDeleting(null)} />
      )}
    </>
  );
}
