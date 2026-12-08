import { useLocation, useNavigate } from 'react-router-dom';
import referenceImage from './assets/images/image.png';
import Login from './pages/Login';
import Register from './pages/Register';

function BackdropDetails() {
  return (
    <div className="auth-backdrop-details" aria-hidden="true">
      <span className="scene-rupee rupee-top-left">₹</span>
      <span className="scene-coin coin-top">₹</span>
      <span className="scene-coin coin-upper-right">₹</span>
      <span className="scene-coin coin-lower-left">₹</span>
      <span className="scene-coin coin-lower-middle">₹</span>
      <span className="scene-rupee rupee-bottom-left">₹</span>
      <span className="scene-rupee rupee-right">₹</span>
      <div className="scene-chart chart-top"><i /><i /><i /></div>
      <div className="scene-chart chart-middle"><i /><i /><i /></div>
      <div className="scene-chip chip-top">AI</div>
      <div className="scene-chip chip-bottom">AI</div>
      <span className="scene-star">✦</span>
    </div>
  );
}

export default function AuthPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const activeForm = location.pathname === '/register' ? 'signup' : 'login';
  const chooseForm = (form) => navigate(form === 'signup' ? '/register' : '/login');
  const toggleForm = () => chooseForm(activeForm === 'login' ? 'signup' : 'login');

  return (
    <main className="auth-page">
      <BackdropDetails />
      <section className="auth-left">
        <div className="ai-finance-art" role="img" aria-label="FinSmart AI financial illustration">
          <img src={referenceImage} alt="" />
        </div>
        <div className="hero-brand">FinSmart</div>
        <h1>Smart Expense Prediction<br />&amp; Financial Mastery</h1>
        <p>Predict. Track. Analyse Your Money.</p>
      </section>

      <section className="auth-right">
        <div className="mobile-brand">Fin<span>Smart</span></div>
        <div className="auth-glass-card">
          <button
            type="button"
            className={`auth-mode-toggle ${activeForm === 'signup' ? 'signup-selected' : ''}`}
            onClick={toggleForm}
            aria-label={`Switch to ${activeForm === 'login' ? 'signup' : 'login'}`}
          >
            <span>Login / Signup</span>
            <span className="toggle-track"><span /></span>
          </button>
          <div className="auth-forms">
            {activeForm === 'login'
              ? <Login onSwitch={() => chooseForm('signup')} />
              : <Register onSwitch={() => chooseForm('login')} />}
          </div>
        </div>
      </section>
    </main>
  );
}
