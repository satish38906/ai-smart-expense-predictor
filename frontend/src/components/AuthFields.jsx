function FieldIcon({ name }) {
  if (name === 'person') {
    return (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <circle cx="10" cy="6.1" r="3" />
        <path d="M4.6 16.4c.5-2.6 2.4-4.1 5.4-4.1s4.9 1.5 5.4 4.1" />
      </svg>
    );
  }
  if (name === 'lock') {
    return (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <rect x="4.3" y="8.5" width="11.4" height="8" rx="1.7" />
        <path d="M6.7 8.5V6.1a3.3 3.3 0 0 1 6.6 0v2.4M10 11.6v1.9" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <rect x="3" y="4.5" width="14" height="11" rx="1.8" />
      <path d="m4 6 6 4.6L16 6" />
    </svg>
  );
}

export function AuthField({ id, label, icon, error, children }) {
  return (
    <div className={`auth-field ${error ? 'has-error' : ''}`}>
      <label className="visually-hidden" htmlFor={id}>{label}</label>
      <div className="auth-control">
        <span className="auth-field-icon"><FieldIcon name={icon} /></span>
        {children}
      </div>
      {error && <small className="auth-field-error" id={`${id}-error`}>{error}</small>}
    </div>
  );
}

export function PasswordField({ id, value, onChange, autoComplete, visible, onToggle, error, placeholder = 'Password' }) {
  return (
    <>
      <input
        id={id}
        className="auth-control-input"
        type={visible ? 'text' : 'password'}
        value={value}
        onChange={onChange}
        autoComplete={autoComplete}
        placeholder={placeholder}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : undefined}
      />
      <button
        className="password-visibility"
        type="button"
        onClick={onToggle}
        aria-label={visible ? 'Hide password' : 'Show password'}
      >
        <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <path d="M2 10s2.8-4.5 8-4.5 8 4.5 8 4.5-2.8 4.5-8 4.5S2 10 2 10Z" />
          <circle cx="10" cy="10" r="2" />
          {visible && <path d="m4 4 12 12" />}
        </svg>
      </button>
    </>
  );
}
