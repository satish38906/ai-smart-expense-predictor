import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../auth';
import { AuthField, PasswordField } from '../components/AuthFields';

export default function Login({ onSwitch }) {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ identifier: '', password: '' });
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState('');
  const [forgotMessage, setForgotMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  const update = (field) => (event) => {
    setForm((current) => ({ ...current, [field]: event.target.value }));
  };

  const submit = async (event) => {
    event.preventDefault();
    const nextErrors = {};
    const identifier = form.identifier.trim();
    if (!identifier) nextErrors.identifier = 'Email or phone number is required';
    else if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(identifier)) {
      nextErrors.identifier = /^\+?[\d\s()-]{7,20}$/.test(identifier)
        ? 'Phone-number login is not available yet. Use your account email.'
        : 'Enter a valid email address';
    }
    if (!form.password) nextErrors.password = 'Password is required';
    setErrors(nextErrors);
    setMessage('');
    if (Object.keys(nextErrors).length) return;

    setBusy(true);
    try {
      await login(identifier, form.password);
      navigate('/dashboard', { replace: true });
    } catch (error) {
      setMessage(error.message);
      setErrors(error.details || {});
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="auth-form login-form" aria-label="Login form">
      <header className="form-heading">
        <h2>Welcome Back!</h2>
        <p>Log in to your FinSmart account</p>
      </header>
      {message && <div className="form-message" role="alert">{message}</div>}
      <form onSubmit={submit} noValidate>
        <AuthField id="login-identifier" label="Email/Phone Number" icon="email" error={errors.identifier || errors.email}>
          <input
            id="login-identifier"
            className="auth-control-input"
            type="text"
            autoComplete="username"
            placeholder="Email/Phone Number"
            value={form.identifier}
            onChange={update('identifier')}
            aria-invalid={Boolean(errors.identifier || errors.email)}
          />
        </AuthField>
        <AuthField id="login-password" label="Password" icon="lock" error={errors.password}>
          <PasswordField
            id="login-password"
            value={form.password}
            onChange={update('password')}
            autoComplete="current-password"
            visible={showPassword}
            onToggle={() => setShowPassword((visible) => !visible)}
            error={errors.password}
          />
        </AuthField>
        {forgotMessage && <div className="form-message form-info" role="status">{forgotMessage}</div>}
        <button className="auth-submit" type="submit" disabled={busy}>
          {busy ? <><span className="button-spinner" />Signing in…</> : 'Login'}
        </button>
        <button
          type="button"
          className="forgot-link"
          onClick={() => setForgotMessage('Password reset is not available yet. Please contact your FinSmart administrator.')}
        >
          Forgot Password?
        </button>
      </form>
      <p className="form-switch-copy">
        Don’t have an account? <button type="button" onClick={onSwitch}>Sign Up</button>
      </p>
    </section>
  );
}
