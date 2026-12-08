import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../auth';
import { AuthField, PasswordField } from '../components/AuthFields';

export default function Register({ onSwitch }) {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: '', email: '', password: '', confirm: '', terms: false });
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const update = (field) => (event) => {
    const value = field === 'terms' ? event.target.checked : event.target.value;
    setForm((current) => ({ ...current, [field]: value }));
  };

  const submit = async (event) => {
    event.preventDefault();
    const nextErrors = {};
    if (form.name.trim().length < 2) nextErrors.name = 'Name must be at least 2 characters';
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email.trim())) nextErrors.email = 'Enter a valid email address';
    if (form.password.length < 8 || form.password.length > 128) nextErrors.password = 'Password must be 8-128 characters';
    else if (!/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) nextErrors.password = 'Use at least one letter and one number';
    if (form.confirm !== form.password) nextErrors.confirm = 'Passwords do not match';
    if (!form.terms) nextErrors.terms = 'Please accept the Terms & Conditions';
    setErrors(nextErrors);
    setMessage('');
    if (Object.keys(nextErrors).length) return;

    setBusy(true);
    try {
      await register({ name: form.name.trim(), email: form.email.trim(), password: form.password });
      navigate('/dashboard', { replace: true });
    } catch (error) {
      setMessage(error.message);
      setErrors(error.details || {});
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="auth-form signup-form" aria-label="Signup form">
      <header className="form-heading">
        <h2>Create Account</h2>
        <p>Sign up to get started with AI predictions</p>
      </header>
      {message && <div className="form-message" role="alert">{message}</div>}
      <form onSubmit={submit} noValidate>
        <AuthField id="signup-name" label="Full Name" icon="person" error={errors.name}>
          <input
            id="signup-name"
            className="auth-control-input"
            type="text"
            autoComplete="name"
            placeholder="Full Name"
            value={form.name}
            onChange={update('name')}
            aria-invalid={Boolean(errors.name)}
          />
        </AuthField>
        <AuthField id="signup-email" label="Email Address" icon="email" error={errors.email}>
          <input
            id="signup-email"
            className="auth-control-input"
            type="email"
            autoComplete="email"
            placeholder="Email Address"
            value={form.email}
            onChange={update('email')}
            aria-invalid={Boolean(errors.email)}
          />
        </AuthField>
        <AuthField id="signup-password" label="Password" icon="lock" error={errors.password}>
          <PasswordField
            id="signup-password"
            value={form.password}
            onChange={update('password')}
            autoComplete="new-password"
            visible={showPassword}
            onToggle={() => setShowPassword((visible) => !visible)}
            error={errors.password}
          />
        </AuthField>
        <AuthField id="signup-confirm" label="Confirm Password" icon="lock" error={errors.confirm}>
          <PasswordField
            id="signup-confirm"
            value={form.confirm}
            onChange={update('confirm')}
            autoComplete="new-password"
            visible={showConfirmPassword}
            onToggle={() => setShowConfirmPassword((visible) => !visible)}
            error={errors.confirm}
            placeholder="Confirm Password"
          />
        </AuthField>
        <div className="terms-field">
          <label>
            <input type="checkbox" checked={form.terms} onChange={update('terms')} />
            <span>I agree to the Terms of Service &amp; Privacy Policy</span>
          </label>
          {errors.terms && <small className="auth-field-error">{errors.terms}</small>}
        </div>
        <button className="auth-submit" type="submit" disabled={busy}>
          {busy ? <><span className="button-spinner" />Creating account…</> : 'Sign Up'}
        </button>
      </form>
      <p className="form-switch-copy">
        Already have an account? <button type="button" onClick={onSwitch}>Log In</button>
      </p>
    </section>
  );
}
