import { useState } from 'react';
import { api } from '../api';
import { useAuth } from '../auth';
import { Alert, Field, PageHeader } from '../components/ui';
import { CURRENCIES, dateLabel } from '../format';

export default function Profile() {
  const { user, setUser, logout } = useAuth();

  // ----- profile form -----
  const [form, setForm] = useState({ name: user.name, currency: user.currency, savings_goal_percent: String(user.savings_goal_percent) });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const saveProfile = async (e) => {
    e.preventDefault();
    const errs = {};
    if (form.name.trim().length < 2) errs.name = 'Name must be at least 2 characters';
    const goal = Number(form.savings_goal_percent);
    if (form.savings_goal_percent === '' || !Number.isInteger(goal) || goal < 0 || goal > 90) {
      errs.savings_goal_percent = 'Enter a whole number between 0 and 90';
    }
    setErrors(errs);
    setNotice('');
    setError('');
    if (Object.keys(errs).length) return;

    setBusy(true);
    try {
      const updated = await api.put('/profile', { name: form.name.trim(), currency: form.currency, savings_goal_percent: goal });
      setUser(updated);
      setNotice('Profile updated');
    } catch (err) {
      setError(err.message);
      setErrors(err.details || {});
    } finally {
      setBusy(false);
    }
  };

  // ----- password form -----
  const [pw, setPw] = useState({ current_password: '', new_password: '', confirm: '' });
  const [pwErrors, setPwErrors] = useState({});
  const [pwBusy, setPwBusy] = useState(false);
  const [pwNotice, setPwNotice] = useState('');
  const [pwError, setPwError] = useState('');

  const changePassword = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!pw.current_password) errs.current_password = 'Enter your current password';
    if (pw.new_password.length < 8) errs.new_password = 'Password must be at least 8 characters';
    else if (!/[A-Za-z]/.test(pw.new_password) || !/\d/.test(pw.new_password)) errs.new_password = 'Use at least one letter and one number';
    if (pw.confirm !== pw.new_password) errs.confirm = 'Passwords do not match';
    setPwErrors(errs);
    setPwNotice('');
    setPwError('');
    if (Object.keys(errs).length) return;

    setPwBusy(true);
    try {
      await api.put('/profile/password', { current_password: pw.current_password, new_password: pw.new_password });
      setPw({ current_password: '', new_password: '', confirm: '' });
      setPwNotice('Password changed');
    } catch (err) {
      setPwError(err.message);
      setPwErrors(err.details || {});
    } finally {
      setPwBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Profile & settings" subtitle={`Member since ${dateLabel(user.created_at)}`}>
        <button className="btn btn-outline-danger" onClick={logout}>Log out</button>
      </PageHeader>

      <div className="row g-3">
        <div className="col-lg-6">
          <div className="card">
            <div className="card-header">Your details</div>
            <div className="card-body">
              <Alert type="success" onClose={() => setNotice('')}>{notice}</Alert>
              <Alert>{error}</Alert>
              <form onSubmit={saveProfile} noValidate>
                <Field label="Email"><input className="form-control" value={user.email} disabled readOnly /></Field>
                <Field label="Full name" error={errors.name}>
                  <input className={`form-control ${errors.name ? 'is-invalid' : ''}`} value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })} />
                </Field>
                <Field label="Currency" error={errors.currency}>
                  <select className="form-select" value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value })}>
                    {CURRENCIES.map((c) => <option key={c}>{c}</option>)}
                  </select>
                </Field>
                <Field label="Monthly savings goal (% of income)" error={errors.savings_goal_percent}
                  hint="Used by the AI to calculate your saving target">
                  <input type="number" min="0" max="90" className={`form-control ${errors.savings_goal_percent ? 'is-invalid' : ''}`}
                    value={form.savings_goal_percent} onChange={(e) => setForm({ ...form, savings_goal_percent: e.target.value })} />
                </Field>
                <button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button>
              </form>
            </div>
          </div>
        </div>

        <div className="col-lg-6">
          <div className="card">
            <div className="card-header">Change password</div>
            <div className="card-body">
              <Alert type="success" onClose={() => setPwNotice('')}>{pwNotice}</Alert>
              <Alert>{pwError}</Alert>
              <form onSubmit={changePassword} noValidate>
                <Field label="Current password" error={pwErrors.current_password}>
                  <input type="password" className={`form-control ${pwErrors.current_password ? 'is-invalid' : ''}`} value={pw.current_password}
                    onChange={(e) => setPw({ ...pw, current_password: e.target.value })} autoComplete="current-password" />
                </Field>
                <Field label="New password" error={pwErrors.new_password}>
                  <input type="password" className={`form-control ${pwErrors.new_password ? 'is-invalid' : ''}`} value={pw.new_password}
                    onChange={(e) => setPw({ ...pw, new_password: e.target.value })} autoComplete="new-password" />
                </Field>
                <Field label="Confirm new password" error={pwErrors.confirm}>
                  <input type="password" className={`form-control ${pwErrors.confirm ? 'is-invalid' : ''}`} value={pw.confirm}
                    onChange={(e) => setPw({ ...pw, confirm: e.target.value })} autoComplete="new-password" />
                </Field>
                <button className="btn btn-primary" disabled={pwBusy}>{pwBusy ? 'Updating…' : 'Update password'}</button>
              </form>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
